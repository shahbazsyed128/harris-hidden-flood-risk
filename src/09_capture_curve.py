"""Capture curves for the Hurricane Harvey test: does ranking tracts by the flag's own score find Harvey claims outside
the SFHA better than simple alternatives?

Population: residential parcels outside the SFHA (today's NFHL, interior point; housing stock as of 2017, HCAD yr_impr
<= 2017, as in the primary Harvey test) and Harvey NFIP claims outside the SFHA (floodZoneCurrent B, C or X; the primary
placement rule of src/06_validation_harvey.py), in the 2020 tracts with at least 50 such parcels (the tracts the claims
trigger can flag; all have a model estimate).

Each method ranks the tracts by a score (higher = riskier). Adding tracts from the highest score down traces the
cumulative share of outside-SFHA residential parcels (x) against the cumulative share of outside-SFHA Harvey claims
(y). Tied scores enter together (a straight segment: the expected curve under random order within the tie).

  a. pre-2017 NFIP claims per 1,000 residential parcels (the score behind the pre-2017 flag)
  b. share of the tract's residential parcels in the 500-year zone (0.2% annual chance)
  c. mean distance to the nearest NHD stream over the tract's 30 m grid cells (closer = higher; src/09_ml_optional.py)
  d. NRI flood risk score, the higher of the inland and coastal scores (NRI v1.20)
  e. the supplement's random-forest estimate (set A), trained on the pre-2017 claims trigger, out-of-fold under the
     spatial cross-validation (src/09_ml_harvey.py)
  f. random order: the diagonal (expected value; no interval)

Reported per method: % of outside-SFHA Harvey claims captured when the top-ranked tracts hold the same share of
outside-SFHA parcels as the pre-2017 flag (linear interpolation along the curve), and the area under the capture curve
(0.5 = random). 95% intervals: cluster bootstrap over tracts (2,000 resamples, the seed of src/06_validation_harvey.py);
the same resamples are used for every method, so differences from method a have paired intervals.

    python src/09_capture_curve.py   (after src/06_validation_harvey.py and src/09_ml_harvey.py)
Outputs: outputs/tables/capture_curve.csv, outputs/tables/capture_curve_points.csv, outputs/capture_summary.json,
         outputs/notes/capture_curve.md, outputs/tables/table_capture.md, outputs/figures/fig6_capture_curve.png/.svg,
         outputs/figures/captions_capture.md
"""
from __future__ import annotations

import json
import os

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import NOTES, PROCESSED, ROOT, TABLES, git_commit, md_table  # noqa: E402

N_BOOT, SEED = 2000, 20170825          # as src/06_validation_harvey.py
FIG = ROOT / "outputs" / "figures"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
# (key, label, color, line style); colors checked with the dataviz palette validator (light surface)
METHODS = [
    ("claims", "a. Pre-2017 claims per 1,000 parcels (the flag's score)", "#c94a10", "-"),
    ("z500", "b. Share of parcels in the 500-year zone", "#257de0", "--"),
    ("stream", "c. Mean distance to nearest stream (closer first)", "#00b894", "-."),
    ("nri", "d. NRI flood risk score (higher of inland, coastal)", "#f2a600", (0, (1, 1.2))),
    ("model", "e. Model estimate (random forest, set A, out-of-fold)", "#6a4ce2", (0, (5, 1.5, 1, 1.5))),
]
RANDOM_LABEL = "f. Random order (expected)"


def curve(score: np.ndarray, x: np.ndarray, y: np.ndarray, w: np.ndarray | None = None
          ) -> tuple[np.ndarray, np.ndarray]:
    """Cumulative shares (x, y) at the end of each tie group, highest score first; starts at (0, 0).
    w: tract multiplicities (bootstrap counts), shape (B, T) or None."""
    order = np.argsort(-score, kind="stable")
    s = score[order]
    ends = np.r_[np.nonzero(np.diff(s))[0], len(s) - 1]          # last index of each tie group
    xs, ys = (x[order], y[order]) if w is None else (w[:, order] * x[order], w[:, order] * y[order])
    cx, cy = np.cumsum(xs, axis=-1), np.cumsum(ys, axis=-1)
    cx, cy = cx[..., ends] / cx[..., -1:], cy[..., ends] / cy[..., -1:]
    zero = np.zeros(cx.shape[:-1] + (1,))
    return np.concatenate([zero, cx], axis=-1), np.concatenate([zero, cy], axis=-1)


def at(cx: np.ndarray, cy: np.ndarray, x0: float) -> np.ndarray:
    if cx.ndim == 1:
        return np.interp(x0, cx, cy)
    return np.array([np.interp(x0, a, b) for a, b in zip(cx, cy)])


def area(cx: np.ndarray, cy: np.ndarray) -> np.ndarray:
    return np.sum(np.diff(cx, axis=-1) * (cy[..., 1:] + cy[..., :-1]) / 2, axis=-1)


def main() -> None:
    t = pd.read_parquet(PROCESSED / "harvey_capture_tracts.parquet").set_index("GEOID")
    tr = pd.read_parquet(PROCESSED / "tracts_risk.parquet", columns=["GEOID", "res_parcels", "z500_parcels",
                                                                    "IFLD_RISKS", "CFLD_RISKS"]).set_index("GEOID")
    feats = pd.read_parquet(PROCESSED / "ml_tracts.parquet", columns=["GEOID", "dist_stream_mean"]).set_index("GEOID")
    oof = pd.read_parquet(PROCESSED / "ml_harvey_oof.parquet").set_index("GEOID")
    u = t[t.eligible].copy()
    u["z500"] = tr.z500_parcels.reindex(u.index) / tr.res_parcels.reindex(u.index)
    u["stream"] = -feats.dist_stream_mean.reindex(u.index)
    u["nri"] = tr[["IFLD_RISKS", "CFLD_RISKS"]].reindex(u.index).max(axis=1)
    u["model"] = oof.oof_rf_A.reindex(u.index)
    u["claims"] = u.pre_per1k
    missing = {k: int(u[k].isna().sum()) for k, *_ in METHODS}
    if any(missing.values()):
        raise SystemExit(f"tracts without a score: {missing}")
    x = u.non_sfha_parcels.to_numpy(float)
    y = u.harvey_claims_outside_sfha.to_numpy(float)
    x0 = float(x[u.trig_pre2017.to_numpy()].sum() / x.sum())      # the flag's share of outside-SFHA parcels
    flag_y = float(y[u.trig_pre2017.to_numpy()].sum() / y.sum())

    rng = np.random.default_rng(SEED)
    T = len(u)
    w = rng.multinomial(T, np.full(T, 1 / T), size=N_BOOT).astype(float)
    res, pts, boot = [], [], {}
    for key, label, *_ in METHODS:
        sc = u[key].to_numpy(float)
        cx, cy = curve(sc, x, y)
        bx, by = curve(sc, x, y, w)
        boot[key] = {"cap": at(bx, by, x0), "auc": area(bx, by)}
        res.append({"method": label, "key": key, "captured_pct": 100 * float(at(cx, cy, x0)),
                    "captured_ci95": [100 * float(v) for v in np.percentile(boot[key]["cap"], [2.5, 97.5])],
                    "area": float(area(cx, cy)),
                    "area_ci95": [float(v) for v in np.percentile(boot[key]["auc"], [2.5, 97.5])],
                    "tie_groups": int(len(cx) - 1)})
        pts.append(pd.DataFrame({"method": key, "cum_pct_parcels": 100 * cx, "cum_pct_claims": 100 * cy}))
    for r in res:   # paired differences from the flag's own score (a), same resamples
        if r["key"] == "claims":
            continue
        dc = boot["claims"]["cap"] - boot[r["key"]]["cap"]
        da = boot["claims"]["auc"] - boot[r["key"]]["auc"]
        r["diff_a_captured_pts"] = res[0]["captured_pct"] - r["captured_pct"]
        r["diff_a_captured_ci95"] = [100 * float(v) for v in np.percentile(dc, [2.5, 97.5])]
        r["diff_a_area"] = float(res[0]["area"] - r["area"])
        r["diff_a_area_ci95"] = [float(v) for v in np.percentile(da, [2.5, 97.5])]
    res.append({"method": RANDOM_LABEL, "key": "random", "captured_pct": 100 * x0, "captured_ci95": None,
                "area": 0.5, "area_ci95": None})
    pts.append(pd.DataFrame({"method": "random", "cum_pct_parcels": [0.0, 100.0], "cum_pct_claims": [0.0, 100.0]}))

    out = pd.DataFrame([{k: (f"{v[0]:.6f}-{v[1]:.6f}" if isinstance(v, list) else v) for k, v in r.items()}
                        for r in res])
    out.to_csv(TABLES / "capture_curve.csv", index=False, float_format="%.6f")
    pd.concat(pts).to_csv(TABLES / "capture_curve_points.csv", index=False, float_format="%.4f")
    summary = {"commit": git_commit(), "tracts": T, "non_sfha_parcels": int(x.sum()),
               "harvey_claims_outside_sfha": float(y.sum()),
               "flag_pct_parcels": 100 * x0, "flag_pct_claims": 100 * flag_y,
               "flag_tracts": int(u.trig_pre2017.sum()), "methods": res,
               "bootstrap": f"cluster bootstrap over tracts, {N_BOOT} resamples, seed {SEED}"}
    (ROOT / "outputs" / "capture_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    figure(summary, pd.concat(pts))
    tables(summary)
    for r in res:
        ci = r["captured_ci95"]
        print(f"{r['method']}: captured {r['captured_pct']:.1f}%" + (f" ({ci[0]:.1f}-{ci[1]:.1f})" if ci else "")
              + f", area {r['area']:.3f}" + (f" ({r['area_ci95'][0]:.3f}-{r['area_ci95'][1]:.3f})" if ci else ""))


def figure(s: dict, pts: pd.DataFrame) -> None:
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS, "svg.fonttype": "none",
                         "savefig.dpi": 600, "figure.dpi": 100, "svg.hashsalt": "harris-hidden-flood-risk"})
    fig, ax = plt.subplots(figsize=(7.2, 4.6), constrained_layout=True)
    x0 = s["flag_pct_parcels"]
    ax.axvline(x0, color=AXIS, linewidth=0.9, zorder=0)
    r = pts[pts.method == "random"]
    ax.plot(r.cum_pct_parcels, r.cum_pct_claims, color="#8a8a8a", linewidth=1.2, linestyle=(0, (4, 3)),
            label=RANDOM_LABEL)
    by_key = {m["key"]: m for m in s["methods"]}
    for key, label, color, ls in METHODS[::-1]:          # the flag's score drawn last, on top
        p = pts[pts.method == key]
        m = by_key[key]
        ax.plot(p.cum_pct_parcels, p.cum_pct_claims, color=color, linewidth=2.0 if key == "claims" else 1.5,
                linestyle=ls, label=f"{label}: {m['captured_pct']:.1f}%, area {m['area']:.2f}",
                solid_capstyle="round", zorder=3 if key == "claims" else 2)
    ax.plot([x0], [s["flag_pct_claims"]], "o", color="#c94a10", markersize=8, markeredgecolor="white",
            markeredgewidth=1.5, zorder=4)
    ax.annotate(f"Pre-2017 flag: {s['flag_pct_parcels']:.1f}% of parcels,\n{s['flag_pct_claims']:.1f}% of Harvey "
                "claims (outside the SFHA)", xy=(x0, s["flag_pct_claims"]), xytext=(3, 88),
                fontsize=7.5, color=INK, arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.7})
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Cumulative % of residential parcels outside the SFHA (tracts ranked by score)")
    ax.set_ylabel("Cumulative % of Harvey claims outside the SFHA")
    ax.grid(color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    h, lab = ax.get_legend_handles_labels()
    order = [lab.index(l) for l in sorted(lab)]
    ax.legend([h[i] for i in order], [lab[i] for i in order], loc="lower right", fontsize=7, frameon=False,
              title=f"Captured at {x0:.1f}% of parcels; area under the curve", title_fontsize=7, alignment="left",
              handlelength=3.2)
    fig.text(0.01, -0.01, f"{s['tracts']:,} tracts with at least 50 residential parcels improved by 2017. Claims placed by floodZoneCurrent "
             "and 2020 tract. Source: src/09_capture_curve.py.", fontsize=7, color=INK2, ha="left", va="top")
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"fig6_capture_curve.{ext}", bbox_inches="tight", facecolor="white",
                    metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)
    cap = ("**Figure 6.** Capture curves for Hurricane Harvey NFIP claims outside the SFHA. Tracts with at least 50 "
           "residential parcels improved by 2017 are ranked by each score, from the highest; the curve gives the cumulative share of "
           "residential parcels outside the SFHA (x) against the cumulative share of Harvey claims outside the SFHA "
           "(y). The dot marks the pre-2017 hidden-risk flag. Legend: share of claims captured at the flag's share of "
           "parcels, and the area under the curve (0.5 for random order). The model estimate is out-of-fold under "
           "spatial cross-validation (Supplementary Text S1). 95% intervals: Table 5.")
    (FIG / "captions_capture.md").write_text("# Figure caption (capture curves)\n\n" + cap + "\n", encoding="utf-8")
    print("wrote outputs/figures/fig6_capture_curve.png/.svg, captions_capture.md")


def tables(s: dict) -> None:
    def ci(v, nd, scale=1.0):
        return "" if v is None else f"{v[0] * scale:.{nd}f}-{v[1] * scale:.{nd}f}"
    short = {"claims": "Pre-2017 claims per 1,000 parcels (the flag's score)", "z500": "Share of parcels in 500-year zone",
             "stream": "Distance to nearest stream", "nri": "NRI flood risk score", "model": "Model estimate (out-of-fold)",
             "random": "Random order (expected)"}
    rows = []
    for m in s["methods"]:
        cap, ar = m["captured_ci95"], m["area_ci95"]
        rows.append({"Ranking score": short[m["key"]],
                     "Claims captured, % (95% CI)": f"{m['captured_pct']:.1f}" + (f" ({ci(cap, 1)})" if cap else ""),
                     "Area under the curve (95% CI)": f"{m['area']:.3f}" + (f" ({ci(ar, 3)})" if ar else ""),
                     "Difference in claims captured, points (95% CI)": "" if "diff_a_captured_ci95" not in m else
                         f"{m['diff_a_captured_pts']:.1f} ({ci(m['diff_a_captured_ci95'], 1)})",
                     "Difference in area (95% CI)": "" if "diff_a_area_ci95" not in m else
                         f"{m['diff_a_area']:.3f} ({ci(m['diff_a_area_ci95'], 3)})"})
    df = pd.DataFrame(rows)
    md = ["# Table. Harvey claims outside the SFHA captured by ranking tracts on each score", "",
          f"{s['tracts']:,} 2020 tracts with at least 50 residential parcels improved by 2017; {s['non_sfha_parcels']:,} "
          f"such parcels and {s['harvey_claims_outside_sfha']:,.0f} Harvey NFIP claims outside the SFHA (claims placed by "
          "their current flood zone and tract, as in Table 4). Captured: share of those claims in the top-ranked tracts "
          f"holding {s['flag_pct_parcels']:.1f}% of the parcels, the share flagged by the pre-2017 claims trigger. "
          "Area: area under the capture curve (Figure 6); 0.5 for random order. Differences: the flag's score minus "
          "the other score (positive: the flag's score captures more); 95% intervals from a cluster bootstrap over "
          "tracts (2,000 resamples, the same resamples for every score). Source: `outputs/capture_summary.json` "
          "(src/09_capture_curve.py).", ""]
    (TABLES / "table_capture.md").write_text("\n".join(md + md_table(df)) + "\n", encoding="utf-8")
    note = ["# Capture curves for the Harvey test", "", f"Generated by `src/09_capture_curve.py` (build {s['commit']}).",
            "", md[2], ""] + md_table(df)
    (NOTES / "capture_curve.md").write_text("\n".join(note) + "\n", encoding="utf-8")
    print("wrote outputs/tables/capture_curve.csv, table_capture.md, outputs/notes/capture_curve.md")


if __name__ == "__main__":
    main()
