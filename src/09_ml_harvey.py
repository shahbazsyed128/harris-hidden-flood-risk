"""Hurricane Harvey test of the model estimate: does a model trained on pre-2017 claims point to Harvey losses?

The flag's Harvey test (src/06_validation_harvey.py) rebuilds the claims trigger from claims before 2017 and
compares Harvey claims per 1,000 residential parcels outside the SFHA in flagged and other tracts. This script
puts the model estimate (src/09_ml_optional.py) on the same footing:

1. target: the pre-2017 claims trigger (claims with yearOfLoss < 2017 per 1,000 residential parcels improved by 2017,
   top quarter of tracts with at least 50 such parcels), the same tracts as the flag's primary Harvey test;
2. a random forest on the saved tract features (data/processed/ml_tracts.parquet) with the same spatial
   cross-validation as Phase 9 (10 k-means clusters, 5 folds, 5 repeats); out-of-fold probabilities averaged
   over the repeats, so no tract is scored by a model that saw its own label;
3. model flag: the top quarter of the modelled tracts by that estimate (as the claims trigger takes the top
   quarter by claims rate);
4. Harvey claims per 1,000 residential parcels outside the SFHA, model-flagged vs not, with the same cluster
   bootstrap and claim placement as src/06_validation_harvey.py.

Compared: the pre-2017 claims flag; the model with physical predictors only (set P) and with the FEMA zone
shares (set A); and the tract's SFHA share alone, ranked the same way (no model). A last comparison asks whether
the model finds Harvey losses that the claims flag misses: among tracts the pre-2017 claims flag does not mark,
model-flagged vs other tracts.

Caveat: the predictors are not all pre-Harvey. Terrain changes little, but impervious surface is NLCD 2021 and
the FEMA zone shares use today's effective maps, as in the flag's
own test.

    python src/09_ml_harvey.py      (needs Phase 4 outputs and data/processed/ml_tracts.parquet from Phase 9)
Outputs: outputs/tables/phase9_ml_harvey.csv, outputs/ml_harvey_summary.json, outputs/notes/phase9_ml_harvey.md,
         data/processed/ml_harvey_oof.parquet (out-of-fold estimates per tract, for src/09_capture_curve.py)
"""
from __future__ import annotations

import importlib.util
import json

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from common import NOTES, PROCESSED, ROOT, TABLES, git_commit, md_table


def load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "src" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = load("validation_harvey", "06_validation_harvey.py")
M = load("ml_optional", "09_ml_optional.py")
SETS = {"P": M.FEATURE_SETS["P"], "A": M.FEATURE_SETS["A"]}
OOF_FILE = PROCESSED / "ml_harvey_oof.parquet"
SET_LABEL = {"P": "physical predictors (set P)", "A": "physical predictors + FEMA zone shares (set A)"}


def oof_estimates(d: pd.DataFrame, xy: np.ndarray, y: np.ndarray) -> dict[str, np.ndarray]:
    """Out-of-fold random-forest probabilities under the Phase 9 spatial CV, averaged over the repeats."""
    oof = {s: np.zeros(len(d)) for s in SETS}
    for rep in range(M.N_REPEATS):
        groups = M.spatial_groups(xy, rep)
        splits = M.GroupKFold(n_splits=M.N_FOLDS, shuffle=True, random_state=rep).split(d, y, groups)
        for tr, te in splits:
            for s, cols in SETS.items():
                m = M.make_model("rf", rep).fit(d[cols].values[tr], y[tr])
                oof[s][te] += m.predict_proba(d[cols].values[te])[:, 1] / M.N_REPEATS
        print(f"repeat {rep + 1}/{M.N_REPEATS} done", flush=True)
    return oof


def top_quarter(score: pd.Series) -> pd.Series:
    return score >= score.quantile(0.75)


def main() -> None:
    # Harvey claims and the pre-2017 trigger, built exactly as in src/06_validation_harvey.py
    j = V.load_phase4()
    claims = pd.read_parquet(V.INTERIM / "nfip_harris.parquet")
    for c in ["yearOfLoss", "occupancyType"]:
        claims[c] = pd.to_numeric(claims[c].astype("object"), errors="coerce").astype(float)
    t20 = V.gpd.read_parquet(V.INTERIM / "tracts2020.parquet")
    t10 = V.gpd.read_parquet(V.INTERIM / "tracts2010.parquet")
    rel = pd.read_parquet(V.INTERIM / "tract_rel_2010_2020.parquet")
    points = V.gpd.read_parquet(V.INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "geometry"])
    w, _ = j.build_crosswalk(points, t10, t20, rel)
    cl, _ = j.assign_claims(claims, w, set(t10.GEOID10), set(t20.GEOID))
    hv = cl[cl.floodEvent == V.HARVEY].copy()
    pre = cl[cl.yearOfLoss < V.BASE_YEAR]

    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry").set_index("GEOID")
    tr = V.stock_tracts("2017").reindex(tracts.index).fillna(0).astype(int)  # housing stock as of 2017, as the flag's test
    tr["pre_per1k"] = np.where(tr.res_parcels > 0, 1000 * pre.groupby("GEOID").w.sum().reindex(tr.index).fillna(0)
                               / tr.res_parcels.replace(0, np.nan), np.nan)
    elig = tr.res_parcels >= V.MIN_PARCELS
    thr_pre = float(tr.loc[elig, "pre_per1k"].quantile(V.Q_MAIN))
    trig_pre = elig & (tr.pre_per1k >= thr_pre)

    # model on the saved Phase 9 features, target = pre-2017 trigger
    f = pd.read_parquet(PROCESSED / "ml_tracts.parquet")
    cols = sorted(set(sum(SETS.values(), [])))
    d = f[f.eligible & f[cols].notna().all(axis=1)].reset_index(drop=True)
    y = trig_pre.reindex(d.GEOID).fillna(False).astype(int).to_numpy()
    cent = V.gpd.read_parquet(PROCESSED / "tracts_risk.parquet").to_crs(M.CRS).set_index("GEOID").loc[d.GEOID].geometry.centroid
    xy = np.column_stack([cent.x, cent.y])
    print(f"modelled tracts: {len(d)} ({int(y.sum())} meet the pre-2017 trigger, threshold {thr_pre:.1f})", flush=True)
    oof = oof_estimates(d, xy, y)
    # saved for the capture curves (src/09_capture_curve.py)
    pd.DataFrame({"GEOID": d.GEOID.values, "oof_rf_P": oof["P"], "oof_rf_A": oof["A"], "target_pre2017": y}
                 ).to_parquet(OOF_FILE, index=False)

    scores = {f"model, {SET_LABEL[s]}": pd.Series(oof[s], index=d.GEOID.values) for s in SETS}
    scores["SFHA share alone (no model)"] = pd.Series(d.sfha_share.values, index=d.GEOID.values)
    auc = {k: float(roc_auc_score(y, v.values)) for k, v in scores.items()}
    flags = {k: top_quarter(v).reindex(tr.index).fillna(False) for k, v in scores.items()}

    rng = np.random.default_rng(V.SEED)
    specs = [("pre-2017 claims flag (the paper's primary test)", trig_pre, None)]
    specs += [(f"top quarter by {k}", fl, None) for k, fl in flags.items()]
    # does the model add anything where the claims flag is silent?
    no_claims_flag = ~trig_pre & tr.index.isin(d.GEOID)
    for k in [f"model, {SET_LABEL['A']}", f"model, {SET_LABEL['P']}"]:
        specs.append((f"top quarter by {k}, among tracts without the pre-2017 claims flag", flags[k], no_claims_flag))

    rows, summ = [], []
    for label, trig, mask in specs:
        r, s = V.evaluate(label, tr, trig, hv, "floodZoneCurrent", rng, mask)
        overlap = (trig & trig_pre).sum() / max(1, (trig | trig_pre).sum())
        s["jaccard_with_claims_flag"] = float(overlap) if mask is None else None
        rows += r
        summ.append(s)
        print(f"{label}: {s['rate_hidden']:.1f} vs {s['rate_neither']:.1f} per 1,000, ratio "
              f"{s['ratio_hidden_neither']:.2f} ({s['ratio_ci95'][0]:.2f}-{s['ratio_ci95'][1]:.2f})", flush=True)

    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "phase9_ml_harvey.csv", index=False, float_format="%.6f")
    summary = {"commit": git_commit(), "pre2017_threshold_per1k": thr_pre, "modelled_tracts": int(len(d)),
               "pre2017_trigger_tracts_modelled": int(y.sum()), "harvey_claims_total": float(hv.w.sum()),
               "oof_auc_vs_pre2017_target": auc, "variants": summ,
               "cv": f"spatial, {M.N_CLUSTERS} k-means clusters, {M.N_FOLDS} folds, {M.N_REPEATS} repeats",
               "bootstrap": f"cluster bootstrap over tracts, {V.N_BOOT} resamples, seed {V.SEED}"}
    (ROOT / "outputs" / "ml_harvey_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    write_note(summary)


def write_note(s: dict) -> None:
    v = s["variants"]
    tab = pd.DataFrame({
        "Tracts compared": [x["variant"] for x in v],
        "Tracts": [x["tracts"] for x in v],
        "Flagged tracts": [x["tracts_triggered"] for x in v],
        "Flagged rate": [round(x["rate_hidden"], 1) for x in v],
        "Other rate": [round(x["rate_neither"], 1) for x in v],
        "Rate ratio": [round(x["ratio_hidden_neither"], 2) for x in v],
        "95% CI": [f"{x['ratio_ci95'][0]:.2f}-{x['ratio_ci95'][1]:.2f}" for x in v],
        "Share of outside-SFHA Harvey claims in flagged tracts (%)": [round(x["pct_outside_claims_in_hidden"], 1) for x in v],
        "Share of outside-SFHA parcels flagged (%)": [round(x["pct_outside_parcels_in_hidden"], 1) for x in v],
        "Agreement with claims flag (Jaccard)": ["" if x["jaccard_with_claims_flag"] is None
                                                  else round(x["jaccard_with_claims_flag"], 2) for x in v],
    })
    auc = "; ".join(f"{k}: {a:.3f}" for k, a in s["oof_auc_vs_pre2017_target"].items())
    md = ["# Harvey test of the model estimate", "",
          f"Generated by `src/09_ml_harvey.py` (build {s['commit']}).", "",
          "Target: the pre-2017 claims trigger (threshold "
          f"{s['pre2017_threshold_per1k']:.1f} claims per 1,000 residential parcels; {s['pre2017_trigger_tracts_modelled']} "
          f"of {s['modelled_tracts']} modelled tracts). Random forest, out-of-fold estimates under {s['cv']}. "
          "Model flag: top quarter of modelled tracts by the estimate. Rates: Harvey claims per 1,000 residential "
          f"parcels outside the SFHA, by today's flood zone and 2020 tract; {s['bootstrap']}.", "",
          f"Out-of-fold AUC against the pre-2017 target: {auc}.", "",
          "Predictors are not all pre-Harvey (NLCD 2021 impervious surface; today's FEMA zone shares).", ""]
    md += md_table(tab)
    (NOTES / "phase9_ml_harvey.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote outputs/tables/phase9_ml_harvey.csv, outputs/ml_harvey_summary.json, outputs/notes/phase9_ml_harvey.md")


if __name__ == "__main__":
    main()
