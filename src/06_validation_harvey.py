"""Hurricane Harvey validation (Task 8): does a hidden-risk flag built only from pre-2017 claims anticipate
where Harvey's flood-insurance claims came from?

Design (out-of-time; avoids using Harvey to predict Harvey)
  1. Claims are allocated to 2020 tracts exactly as in Phase 4 (src/04_join_risk.py: build_crosswalk and
     assign_claims are imported, not re-implemented).
  2. Baseline: claims with yearOfLoss < 2017 only -> pre-2017 claims per 1,000 residential parcels per tract ->
     claims trigger = tract has >= 50 residential parcels and a density >= the 75th percentile of such tracts
     (same rule as the main definition, src/common.py).
     Classification A (primary, no Harvey information): hidden risk = outside the SFHA AND pre-2017 claims trigger.
     Classification B: as A, OR the NRI flood rating is 'Very High' (the full main rule). NRI v1.20 is a 2025
     product whose loss history may include Harvey, so B is not fully out-of-time and is reported second.
  3. Outcome: NFIP claims with floodEvent == "Hurricane Harvey" (OpenFEMA field, "Name given to a flooding
     catastrophe"), allocated to tracts with the same weights.
  4. Each Harvey claim is placed in one group:
       SFHA        floodZoneCurrent is an A or V zone ("Flood zone derived from the FIRM where the insured
                   property is currently located", OpenFEMA); i.e. the claim is inside today's SFHA
       hidden risk floodZoneCurrent is B, C or X and the claim's tract meets the trigger
       neither     floodZoneCurrent is B, C or X and the tract does not meet the trigger
       zone unknown / no tract   reported separately
     Rates use residential parcels as the denominator, with the parcel's FEMA class from today's NFHL
     (interior point): SFHA claims per 1,000 SFHA parcels; hidden-risk claims per 1,000 hidden-risk parcels;
     neither claims per 1,000 parcels that are outside the SFHA and not hidden risk.
  5. Uncertainty: 95% intervals from a cluster bootstrap over tracts (2,000 resamples, fixed seed).

Robustness rows: ratedFloodZone instead of floodZoneCurrent; residential-occupancy claims only; claims thresholds
P66.7 and P90; only tracts where >= 95% of residential parcels lie on FIRM panels that took effect before Harvey
(EFF_DATE < 2017-08-25, from S_FIRM_PAN in the NFHL); a tract-level check that needs no claim flood zone (all
Harvey claims per 1,000 residential parcels in triggered vs other tracts, among tracts where most parcels are
outside the SFHA).

Parcel-level check (independent of claims): share of residential parcels inside the observed flood extent of
Copernicus EMS activation EMSR229 (AOI01 Houston, delineation v2, COSMO-SkyMed imagery of 2017-08-28), by group
(SFHA / pre-2017 hidden risk / neither, parcel classes by interior point), and within 100 m of it. Cluster bootstrap
over tracts as above.

Outputs
  outputs/tables/validation.csv          one row per (variant, group)
  outputs/notes/validation.md            design, results, weaknesses
  outputs/validation_summary.json        headline figures (used by the paper figure)
"""
from __future__ import annotations

import importlib.util
import json
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely

from common import INTERIM, NOTES, NRI_ORDER, PROCESSED, ROOT, TABLES, git_commit, md_table

HARVEY = "Hurricane Harvey"
LANDFALL = pd.Timestamp("2017-08-25")
BASE_YEAR = 2017          # baseline uses yearOfLoss < BASE_YEAR
MIN_PARCELS = 50
Q_MAIN = 0.75
NRI_MIN = "Very High"
PRE_PANEL_MIN = 0.95
N_BOOT, SEED = 2000, 20170825
EMS_ZIP = ROOT / "data" / "raw" / "harvey_extent" / "EMSR229_01HOUSTON_01DELINEATION_MAP_v2_vector.zip"
EMS_PREFIX = "VECTOR/EMSR229_01HOUSTON_01DELINEATION_v2_440000_"
EXTENT_BUFFER_M = 100     # the delineation was extracted from 100 m imagery
RESIDENTIAL_OCCUPANCY = [1, 2, 3, 11, 12, 13, 14, 15, 16]  # as in src/04_join_risk.py
t0 = time.time()


def say(m: str) -> None:
    print(f"[{time.time() - t0:5.0f}s] {m}", flush=True)


def load_phase4():
    spec = importlib.util.spec_from_file_location("join_risk", ROOT / "src" / "04_join_risk.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def zone_group(z: pd.Series) -> pd.Series:
    s = z.fillna("").astype(str).str.strip().str.upper()
    return pd.Series(np.select([s.str.match(r"^(A|V)"), s.str.match(r"^(B|C|X)")], ["SFHA", "outside"], "unknown"),
                     index=z.index)


def boot_ci(num: dict[str, np.ndarray], den: dict[str, np.ndarray], rng) -> dict:
    """Cluster bootstrap over tracts. num/den: per-tract arrays (same tract order) for each group."""
    T = len(next(iter(num.values())))
    counts = rng.multinomial(T, np.full(T, 1 / T), size=N_BOOT)  # resample tracts with replacement
    rates = {g: 1000 * (counts @ num[g]) / (counts @ den[g]) for g in num}
    out = {g: np.percentile(r, [2.5, 97.5]) for g, r in rates.items()}
    out["ratio_hidden_neither"] = np.percentile(rates["hidden risk"] / rates["neither"], [2.5, 97.5])
    return out


def evaluate(label: str, tr: pd.DataFrame, trig: pd.Series, cl: pd.DataFrame, zone_col: str, rng,
             tract_mask: pd.Series | None = None) -> tuple[list[dict], dict]:
    """tr: tract table indexed by GEOID with sfha_parcels / res_parcels; trig: bool per tract;
    cl: allocated Harvey claims (GEOID, w, zone column)."""
    if tract_mask is not None:
        tr, trig = tr[tract_mask], trig[tract_mask]
    trig = trig.reindex(tr.index).fillna(False).astype(bool)
    non = tr.res_parcels - tr.sfha_parcels
    c = cl[cl.GEOID.isin(tr.index)].assign(zg=lambda d: zone_group(d[zone_col]))
    c = c.assign(trig=c.GEOID.map(trig).astype(bool))
    c["group"] = np.select([c.zg == "SFHA", (c.zg == "outside") & c.trig, c.zg == "outside"],
                           ["SFHA", "hidden risk", "neither"], "zone unknown")
    claims_t = c.pivot_table(index="GEOID", columns="group", values="w", aggfunc="sum").reindex(tr.index).fillna(0.0)
    for g in ["SFHA", "hidden risk", "neither", "zone unknown"]:
        if g not in claims_t:
            claims_t[g] = 0.0
    den_t = pd.DataFrame({"SFHA": tr.sfha_parcels, "hidden risk": non.where(trig, 0),
                          "neither": non.where(~trig, 0)}).astype(float)
    total = float(c.w.sum())
    rows, rate = [], {}
    for g in ["SFHA", "hidden risk", "neither", "zone unknown"]:
        k = float(claims_t[g].sum())
        d = float(den_t[g].sum()) if g in den_t else np.nan
        rate[g] = 1000 * k / d if d and d > 0 else np.nan
        rows.append({"variant": label, "group": g, "harvey_claims": k, "pct_of_harvey_claims": 100 * k / total,
                     "residential_parcels": d, "claims_per_1000_parcels": rate[g]})
    ci = boot_ci({g: claims_t[g].to_numpy() for g in den_t}, {g: den_t[g].to_numpy() for g in den_t}, rng)
    for r in rows:
        if r["group"] in ci:
            r["ci95_low"], r["ci95_high"] = ci[r["group"]]
    out_claims = claims_t["hidden risk"].sum() + claims_t["neither"].sum()
    out_parcels = den_t["hidden risk"].sum() + den_t["neither"].sum()
    s = {"variant": label, "tracts": int(len(tr)), "tracts_triggered": int(trig.sum()), "harvey_claims": total,
         "rate_sfha": rate["SFHA"], "rate_hidden": rate["hidden risk"], "rate_neither": rate["neither"],
         "ratio_hidden_neither": rate["hidden risk"] / rate["neither"],
         "ratio_ci95": [float(x) for x in ci["ratio_hidden_neither"]],
         "pct_outside_claims_in_hidden": float(100 * claims_t["hidden risk"].sum() / out_claims),
         "pct_outside_parcels_in_hidden": float(100 * den_t["hidden risk"].sum() / out_parcels)}
    rows.append({"variant": label, "group": "ratio hidden / neither", "claims_per_1000_parcels": s["ratio_hidden_neither"],
                 "ci95_low": s["ratio_ci95"][0], "ci95_high": s["ratio_ci95"][1]})
    return rows, s


def extent_check(points: gpd.GeoDataFrame, pr: pd.DataFrame, trig: pd.Series, rng, tr: pd.DataFrame,
                 hv_per1k: pd.Series) -> tuple[list[dict], dict]:
    """Share of residential parcels inside the Copernicus EMSR229 flood extent, by group, with a tract bootstrap."""
    src = f"/vsizip/{EMS_ZIP.as_posix()}/{EMS_PREFIX}"
    flood = pyogrio.read_dataframe(src + "crisis_information_poly.shp")
    gen = pyogrio.read_dataframe(src + "general_information_poly.shp").to_crs(points.crs)
    assert set(flood.interpret) == {"Flooded Area"}, flood.interpret.unique()
    flood = flood.to_crs(points.crs)
    x, y = points.geometry.x.to_numpy(), points.geometry.y.to_numpy()
    void = gen[gen.reliabilit == "Missing data"].union_all()
    covered = ~shapely.contains_xy(void, x, y)
    fl = flood.union_all()
    inside = {"inside": shapely.contains_xy(fl, x, y),
              f"within {EXTENT_BUFFER_M} m": shapely.contains_xy(fl.buffer(EXTENT_BUFFER_M), x, y)}
    # HCAD yr_impr (year improved) of the parcel's own account: homes built after Harvey cannot have flooded in it
    yr = pd.read_parquet(INTERIM / "parcels_res.parquet", columns=["LOWPARCELID", "yr_impr"])
    assert (yr.LOWPARCELID.values == pr.LOWPARCELID.values).all(), "parcel order mismatch (yr_impr)"
    old = (yr.yr_impr.fillna(9999) <= BASE_YEAR).to_numpy()
    t = trig.reindex(pr.GEOID.values).fillna(False).to_numpy()
    sfha = (pr.class_point == "SFHA_100YR").to_numpy()
    group = np.where(sfha, "SFHA", np.where(t, "hidden risk", "neither"))
    df = pd.DataFrame({"GEOID": pr.GEOID.values, "group": group})[covered]
    rows, summ = [], {"parcels_covered": int(covered.sum()), "parcels_total": int(len(points)),
                      "flood_area_km2": round(float(flood.area.sum()) / 1e6, 1)}
    summ["pct_inside_improved_after_2017"] = float(100 * (~old[inside["inside"]]).mean())
    summ["pct_all_improved_after_2017"] = float(100 * (~old).mean())
    summ["parcels_inside_pre2018"] = int((inside["inside"] & old & covered).sum())
    runs = list(inside.items()) + [(f"inside, yr_impr <= {BASE_YEAR}", inside["inside"])]
    for name, m in runs:
        keep = covered & old if "yr_impr" in name else covered
        d = pd.DataFrame({"GEOID": pr.GEOID.values, "group": group})[keep].assign(f=m[keep].astype(float), n=1.0)
        num = d.pivot_table(index="GEOID", columns="group", values="f", aggfunc="sum").fillna(0.0)
        den = d.pivot_table(index="GEOID", columns="group", values="n", aggfunc="sum").fillna(0.0)
        ci = boot_ci({g: num[g].to_numpy() for g in num}, {g: den[g].to_numpy() for g in num}, rng)
        rate = {g: 1000 * num[g].sum() / den[g].sum() for g in num}
        label = f"Copernicus EMSR229 extent, parcel {name} (no claims used)"
        for g in ["SFHA", "hidden risk", "neither"]:
            rows.append({"variant": label, "group": g, "residential_parcels": float(den[g].sum()),
                         "parcels_flooded": float(num[g].sum()), "flooded_per_1000_parcels": rate[g],
                         "ci95_low": ci[g][0], "ci95_high": ci[g][1]})
        ratio = rate["hidden risk"] / rate["neither"]
        rows.append({"variant": label, "group": "ratio hidden / neither", "flooded_per_1000_parcels": ratio,
                     "ci95_low": ci["ratio_hidden_neither"][0], "ci95_high": ci["ratio_hidden_neither"][1]})
        summ[name] = {"rate_sfha": rate["SFHA"], "rate_hidden": rate["hidden risk"], "rate_neither": rate["neither"],
                      "ratio_hidden_neither": ratio, "ratio_ci95": [float(v) for v in ci["ratio_hidden_neither"]],
                      "pct_all_parcels": float(100 * m[keep].mean())}
        say(f"{label}: hidden {rate['hidden risk']:.1f} vs neither {rate['neither']:.1f} per 1,000 (ratio {ratio:.2f}, "
            f"95% CI {ci['ratio_hidden_neither'][0]:.2f}-{ci['ratio_hidden_neither'][1]:.2f}); SFHA {rate['SFHA']:.1f}")
    # where the flooded parcels are: concentration by tract
    by_t = pd.Series(inside["inside"][covered], index=df.GEOID.values).groupby(level=0).sum().sort_values(ascending=False)
    by_t = by_t[by_t > 0]
    k90 = int((by_t.cumsum() / by_t.sum() < 0.9).sum() + 1)
    top = by_t.head(8).rename("parcels_inside").to_frame()
    top["residential_parcels"] = tr.res_parcels.reindex(top.index)
    top["pre2017_claims_per1k"] = tr.pre_per1k.reindex(top.index)
    top["harvey_claims_per1k"] = hv_per1k.reindex(top.index)
    top["triggered"] = trig.reindex(top.index).fillna(False)
    top["pct_inside_improved_after_2017"] = (pd.Series(~old[inside["inside"]], index=pr.GEOID.values[inside["inside"]])
                                             .groupby(level=0).mean().reindex(top.index) * 100).round(1)
    ll = gpd.GeoSeries(points.geometry[inside["inside"]].to_numpy(), crs=points.crs).to_crs(4326)
    cen = pd.DataFrame({"GEOID": pr.GEOID.values[inside["inside"]], "lon": ll.x, "lat": ll.y}).groupby("GEOID").mean()
    top = top.join(cen)
    summ.update({"tracts_with_flooded_parcels": int(len(by_t)), "tracts_holding_90pct": k90,
                 "top_tracts": top.reset_index(names="GEOID").to_dict(orient="records")})
    return rows, summ


def main() -> None:
    j = load_phase4()
    claims = pd.read_parquet(INTERIM / "nfip_harris.parquet")
    for c in ["amountPaidOnBuildingClaim", "yearOfLoss", "occupancyType"]:
        claims[c] = pd.to_numeric(claims[c].astype("object"), errors="coerce").astype(float)
    t20 = gpd.read_parquet(INTERIM / "tracts2020.parquet")
    t10 = gpd.read_parquet(INTERIM / "tracts2010.parquet")
    rel = pd.read_parquet(INTERIM / "tract_rel_2010_2020.parquet")
    points = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "geometry"])
    pr = pd.read_parquet(PROCESSED / "parcels_risk.parquet", columns=["LOWPARCELID", "GEOID", "class_point"])
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry").set_index("GEOID")
    assert (pr.LOWPARCELID.values == points.LOWPARCELID.values).all(), "parcel order mismatch"

    say("crosswalk and claim allocation (Phase 4 functions)")
    w, _ = j.build_crosswalk(points, t10, t20, rel)
    cl, stats = j.assign_claims(claims, w, set(t10.GEOID10), set(t20.GEOID))  # same input -> same Phase 4 table
    n_harvey_all = int((claims.floodEvent == HARVEY).sum())
    hv = cl[cl.floodEvent == HARVEY].copy()
    pre = cl[cl.yearOfLoss < BASE_YEAR]
    say(f"Harvey claims: {n_harvey_all:,} (allocated weight {hv.w.sum():,.1f}); pre-{BASE_YEAR} claims weight "
        f"{pre.w.sum():,.1f}; Harvey claims with yearOfLoss < {BASE_YEAR}: {int((hv.yearOfLoss < BASE_YEAR).sum())}")

    # tract table: parcels by today's FEMA class
    tr = tracts[["res_parcels", "sfha_parcels", "nri_flood_rating", "claims_all_per1k"]].copy()
    tr["pre_per1k"] = np.where(tr.res_parcels > 0, 1000 * pre.groupby("GEOID").w.sum().reindex(tr.index).fillna(0)
                               / tr.res_parcels.replace(0, np.nan), np.nan)
    elig = tr.res_parcels >= MIN_PARCELS
    nri = tr.nri_flood_rating.map({r: i for i, r in enumerate(NRI_ORDER)}) >= NRI_ORDER.index(NRI_MIN)

    def trig_claims(col: str, q: float) -> tuple[pd.Series, float]:
        thr = float(tr.loc[elig, col].quantile(q))
        return elig & (tr[col] >= thr), thr

    trig_pre, thr_pre = trig_claims("pre_per1k", Q_MAIN)
    trig_all, thr_all = trig_claims("claims_all_per1k", Q_MAIN)
    agree = int((trig_pre & trig_all).sum()), int((trig_pre | trig_all).sum())

    # FIRM panels in effect before Harvey: share of each tract's residential parcels on such panels
    z = ROOT / "data" / "raw" / "nfhl" / "NFHL_48201C.zip"
    pan = pyogrio.read_dataframe(f"/vsizip/{z.as_posix()}/S_FIRM_PAN.shp", columns=["FIRM_PAN", "EFF_DATE"])
    pan["pre"] = pd.to_datetime(pan.EFF_DATE, errors="coerce") < LANDFALL
    pp = gpd.sjoin(points[["geometry"]], pan.to_crs(points.crs)[["pre", "geometry"]], how="left", predicate="within")
    pp = pp[~pp.index.duplicated()]
    on_pre = pd.Series(pp.pre.fillna(False).to_numpy(), index=points.index).groupby(pr.GEOID.values).mean()
    pre_panel_tract = on_pre.reindex(tr.index).fillna(0) >= PRE_PANEL_MIN
    pct_parcels_pre_panel = 100 * float(pp.pre.fillna(False).mean())
    say(f"residential parcels on FIRM panels effective before {LANDFALL.date()}: {pct_parcels_pre_panel:.1f}%; "
        f"tracts with >= {PRE_PANEL_MIN:.0%} of parcels on such panels: {int(pre_panel_tract.sum())}")

    rng = np.random.default_rng(SEED)
    hv_res = hv[hv.occupancyType.isin(RESIDENTIAL_OCCUPANCY)]
    rows, summ = [], []
    specs = [
        ("A: pre-2017 claims trigger (primary)", trig_pre, hv, "floodZoneCurrent", None),
        (f"B: pre-2017 claims OR NRI {NRI_MIN}", trig_pre | nri, hv, "floodZoneCurrent", None),
        ("A, zone = ratedFloodZone", trig_pre, hv, "ratedFloodZone", None),
        ("A, residential-occupancy claims only", trig_pre, hv_res, "floodZoneCurrent", None),
        ("A, threshold P66.7", trig_claims("pre_per1k", 2 / 3)[0], hv, "floodZoneCurrent", None),
        ("A, threshold P90", trig_claims("pre_per1k", 0.90)[0], hv, "floodZoneCurrent", None),
        (f"A, tracts with >= {PRE_PANEL_MIN:.0%} of parcels on pre-Harvey FIRM panels", trig_pre, hv,
         "floodZoneCurrent", pre_panel_tract),
        ("Reference (circular): all-years claims trigger, as on the map", trig_all, hv, "floodZoneCurrent", None),
    ]
    for label, trig, c, zc, mask in specs:
        r, s = evaluate(label, tr, trig, c, zc, rng, mask)
        rows += r
        summ.append(s)
        say(f"{label}: hidden {s['rate_hidden']:.1f} vs neither {s['rate_neither']:.1f} per 1,000 "
            f"(ratio {s['ratio_hidden_neither']:.2f}, 95% CI {s['ratio_ci95'][0]:.2f}-{s['ratio_ci95'][1]:.2f})")

    # tract-level check without claim flood zones: tracts where most parcels are outside the SFHA
    dom = tr.res_parcels.gt(0) & ((tr.res_parcels - tr.sfha_parcels) / tr.res_parcels > 0.5)
    hv_t = hv.groupby("GEOID").w.sum().reindex(tr.index).fillna(0)
    tl = []
    for name, m in [("triggered (pre-2017 claims)", dom & trig_pre), ("not triggered", dom & ~trig_pre)]:
        tl.append({"variant": "Tract-level, tracts > 50% outside SFHA (no claim zone used)", "group": name,
                   "harvey_claims": float(hv_t[m].sum()), "residential_parcels": float(tr.res_parcels[m].sum()),
                   "claims_per_1000_parcels": 1000 * float(hv_t[m].sum() / tr.res_parcels[m].sum()),
                   "tracts": int(m.sum())})
    tl.append({"variant": tl[0]["variant"], "group": "ratio triggered / not",
               "claims_per_1000_parcels": tl[0]["claims_per_1000_parcels"] / tl[1]["claims_per_1000_parcels"]})
    rows += tl

    say("parcel-level check against the Copernicus EMSR229 flood extent")
    ext_rows, ext = extent_check(points, pr, trig_pre, rng, tr,
                                 1000 * hv_t / tr.res_parcels.replace(0, np.nan))
    rows += ext_rows

    top_pre = (claims[claims.yearOfLoss < BASE_YEAR].floodEvent.fillna("(no event name)").value_counts().head(3))
    top_pre_txt = "; ".join(f"{k} ({v:,} claims)" for k, v in top_pre.items())
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "validation.csv", index=False, float_format="%.4f")
    prim = summ[0]
    unassigned = n_harvey_all - hv.w.sum()
    summary = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "harvey_claims_total": n_harvey_all, "harvey_claims_allocated": round(float(hv.w.sum()), 1),
        "harvey_claims_unassigned": round(float(unassigned), 1),
        "baseline": f"yearOfLoss < {BASE_YEAR}", "pre2017_threshold_per1k": round(thr_pre, 1),
        "allyears_threshold_per1k": round(thr_all, 1),
        "tracts_triggered_pre2017": int(trig_pre.sum()), "tracts_triggered_allyears": int(trig_all.sum()),
        "trigger_jaccard_pre_vs_allyears": round(agree[0] / agree[1], 3),
        "pct_parcels_on_pre_harvey_panels": round(pct_parcels_pre_panel, 1),
        "variants": summ,
        "extent_check": ext,
    }
    (ROOT / "outputs" / "validation_summary.json").write_text(json.dumps(summary, indent=1, default=float) + "\n",
                                                              encoding="utf-8")

    # ---------------------------------------------------------------- note
    def tab(variant: str) -> list[str]:
        d = out[out.variant == variant][["group", "harvey_claims", "pct_of_harvey_claims", "residential_parcels",
                                          "claims_per_1000_parcels", "ci95_low", "ci95_high"]]
        return md_table(d)
    srows = pd.DataFrame([{"variant": s["variant"], "tracts": s["tracts"], "triggered tracts": s["tracts_triggered"],
                           "SFHA rate": s["rate_sfha"], "hidden-risk rate": s["rate_hidden"],
                           "neither rate": s["rate_neither"], "ratio hidden/neither": s["ratio_hidden_neither"],
                           "95% CI": f"{s['ratio_ci95'][0]:.2f}-{s['ratio_ci95'][1]:.2f}",
                           "% of outside-SFHA Harvey claims in hidden-risk group": s["pct_outside_claims_in_hidden"],
                           "% of outside-SFHA parcels in hidden-risk group": s["pct_outside_parcels_in_hidden"]}
                          for s in summ])
    L = ["# Hurricane Harvey validation", "",
         f"Generated by `src/06_validation_harvey.py` (build {summary['commit']}).", "",
         "## Design", "",
         f"- **Baseline (no Harvey information):** NFIP claims with `yearOfLoss` < {BASE_YEAR}, allocated to 2020 tracts "
         "with the Phase 4 functions. Claims trigger: tract with at least "
         f"{MIN_PARCELS} residential parcels and pre-{BASE_YEAR} claims per 1,000 residential parcels at or above the "
         f"75th percentile of such tracts (**{thr_pre:.1f}**; the all-years threshold used on the map is {thr_all:.1f}).",
         "- **Classification A (primary):** hidden risk = outside the SFHA and the pre-2017 claims trigger. "
         f"**Classification B:** A or NRI flood rating '{NRI_MIN}' (NRI v1.20 may include Harvey in its loss history, "
         "so B is not fully out-of-time).",
         f"- **Outcome:** {n_harvey_all:,} Harris County NFIP claims with `floodEvent` = \"{HARVEY}\" "
         f"({hv.w.sum():,.1f} allocated to a tract; {unassigned:,.1f} without a usable tract ID).",
         "- **Grouping of each Harvey claim:** SFHA if `floodZoneCurrent` is an A or V zone (the zone of the FIRM "
         "where the property is currently located, i.e. today's map); otherwise (B, C, X) hidden risk if its tract "
         "meets the trigger, else neither. Rates divide by residential parcels in the same group, with parcel classes "
         "from today's NFHL (interior point). Intervals: cluster bootstrap over tracts, "
         f"{N_BOOT:,} resamples.", "",
         "## Primary result (classification A)", ""] + tab(specs[0][0]) + [
         f"Outside the SFHA, Harvey claims per 1,000 residential parcels were **{prim['rate_hidden']:.1f}** in the "
         f"hidden-risk group vs **{prim['rate_neither']:.1f}** in the neither group: a rate ratio of "
         f"**{prim['ratio_hidden_neither']:.2f}** (95% CI {prim['ratio_ci95'][0]:.2f}-{prim['ratio_ci95'][1]:.2f}). "
         f"The hidden-risk group holds {prim['pct_outside_parcels_in_hidden']:.1f}% of residential parcels outside "
         f"the SFHA and received {prim['pct_outside_claims_in_hidden']:.1f}% of the Harvey claims made outside the SFHA. "
         f"Inside the SFHA the rate was {prim['rate_sfha']:.1f}.", "",
         "## All variants", ""] + md_table(srows) + [
         "## Tract-level check (no claim flood zone used)", ""] + md_table(pd.DataFrame(tl)[
             ["group", "tracts", "harvey_claims", "residential_parcels", "claims_per_1000_parcels"]]
             .assign(tracts=lambda d: d.tracts.map(lambda v: "" if pd.isna(v) else f"{int(v):,}"))) + [
         "## Parcel-level check: observed flood extent (no claims used)", "",
         "Source: Copernicus Emergency Management Service, Rapid Mapping activation EMSR229 (Hurricane Harvey), "
         "AOI01 Houston, delineation map v2: flooded areas extracted from COSMO-SkyMed radar imagery of 2017-08-28 "
         f"(source resolution 100 m, extraction scale 1:50,000; {ext['flood_area_km2']:,.1f} km2 of flooded area). "
         f"{ext['parcels_covered']:,} of {ext['parcels_total']:,} residential parcels lie in the mapped area outside "
         "'missing data' areas. Groups use today's parcel class (interior point) and the pre-2017 claims trigger; "
         "the outcome is whether the parcel's interior point lies inside a flooded polygon, or within "
         f"{EXTENT_BUFFER_M} m of one.", ""] + md_table(
             out[out.variant.str.startswith("Copernicus")][["variant", "group", "residential_parcels", "parcels_flooded",
                                                           "flooded_per_1000_parcels", "ci95_low", "ci95_high"]]) + [
         f"Inside the extent, hidden-risk parcels were inside the mapped flood at "
         f"{ext['inside']['ratio_hidden_neither']:.2f} times the rate of other parcels outside the SFHA "
         f"(95% CI {ext['inside']['ratio_ci95'][0]:.2f}-{ext['inside']['ratio_ci95'][1]:.2f}); within "
         f"{EXTENT_BUFFER_M} m, {ext[f'within {EXTENT_BUFFER_M} m']['ratio_hidden_neither']:.2f} "
         f"({ext[f'within {EXTENT_BUFFER_M} m']['ratio_ci95'][0]:.2f}-"
         f"{ext[f'within {EXTENT_BUFFER_M} m']['ratio_ci95'][1]:.2f}); among parcels whose HCAD `yr_impr` (year "
         f"improved) is {BASE_YEAR} or earlier, {ext[f'inside, yr_impr <= {BASE_YEAR}']['ratio_hidden_neither']:.2f} "
         f"({ext[f'inside, yr_impr <= {BASE_YEAR}']['ratio_ci95'][0]:.2f}-"
         f"{ext[f'inside, yr_impr <= {BASE_YEAR}']['ratio_ci95'][1]:.2f}). "
         f"{ext['pct_inside_improved_after_2017']:.1f}% of the parcels inside the extent have `yr_impr` after "
         f"{BASE_YEAR} (county-wide: {ext['pct_all_improved_after_2017']:.1f}%), i.e. much of the mapped flooding fell "
         f"on land that was built on after Harvey. Only {ext['inside']['pct_all_parcels']:.1f}% "
         "of all residential parcels fall inside the extent: radar at 100 m detects open water and largely misses "
         "flooding between buildings and under trees, so most flooded homes are not in this layer. Read it as a "
         "conservative, claims-independent check, not as a count of flooded homes.", "",
         f"The flooded parcels are concentrated: {ext['tracts_with_flooded_parcels']} tracts contain any, and "
         f"{ext['tracts_holding_90pct']} hold 90% of them. The tracts with most parcels inside the extent "
         f"(the pre-2017 trigger threshold is {thr_pre:.1f} claims per 1,000 parcels):", ""] + md_table(
             pd.DataFrame(ext["top_tracts"]).round({"lon": 3, "lat": 3})) + [
         "So the radar layer mostly captures flooding in a few areas of far west Harris County (around 95.7-95.8 W, "
         "29.85-29.94 N) that had little pre-2017 claims history and, in 2017, few homes: Harvey claim rates there are "
         "low and most parcels were improved later. Restricted to parcels improved in 2017 or earlier, only "
         f"{ext['parcels_inside_pre2018']:,} parcels are inside the extent and the hidden-risk vs other comparison is "
         "inconclusive (interval above). This layer therefore cannot confirm or refute the flag for existing homes. "
         "What it does show is that land which flooded in Harvey, with no earlier claims record and so not flagged, "
         "has since been built on: a limit of any claims-history trigger.", "",
         "## Overlap between the pre-2017 and the all-years trigger", "",
         f"Tracts meeting the pre-2017 trigger: {int(trig_pre.sum())}; all-years trigger (map): {int(trig_all.sum())}; "
         f"Jaccard agreement {agree[0] / agree[1]:.3f}. The reference row in the table above uses the all-years trigger, "
         "which includes Harvey itself, and is shown only to size the circularity.", "",
         "## Weaknesses", "",
         "- **Tract level, not parcel level.** Claim locations are published only as block groups (and coordinates "
         "rounded to 0.1 degree), so a claim cannot be matched to a parcel. The test shows that Harvey claims outside "
         "the SFHA were concentrated in the flagged tracts, not that the flagged parcels flooded.",
         "- **Claims are not flooding.** Only insured buildings file NFIP claims, and take-up is lower outside the "
         "SFHA, where purchase is not mandatory for most owners. Differences in take-up between tracts affect both the pre-2017 trigger and the "
         "Harvey outcome, which can inflate the association (tracts with many policies have many claims in both "
         "periods).",
         "- **Today's map, not 2017's.** Parcel classes and `floodZoneCurrent` use current FIRMs; "
         f"{100 - pct_parcels_on_pre(summary):.1f}% of residential parcels lie on panels that took effect on or after "
         f"{LANDFALL.date()}. The pre-Harvey-panel variant restricts to tracts where at least {PRE_PANEL_MIN:.0%} of "
         "parcels are on older panels.",
         "- **Today's parcels.** Residential parcels are the 2026 HCAD inventory, so homes built after 2017 are in the "
         "denominators.",
         f"- **Repeat flooding.** The baseline contains earlier events (largest by claims: {top_pre_txt}); "
         "part of the signal is that the same places flood repeatedly, which is the premise of the method but means "
         "this is not a test on new territory.",
         "- **Zone field.** `floodZoneCurrent` is missing or undetermined for some claims (group 'zone unknown'); "
         "the `ratedFloodZone` variant shows the effect of using the map the policy was rated on instead.",
         "- **Flood extent.** The only claims-independent outcome used is the Copernicus EMSR229 radar delineation, "
         "which under-detects urban and canopy flooding (see above). Other public Harvey extents were reviewed and "
         "not used: the USGS inundation layers (doi:10.5066/F7VH5N3N) cover only the San Jacinto basin in north "
         "Harris; the FEMA 3 m depth grid is about 39 GB and is no longer on FEMA's own host; the PRIMo hindcast "
         "(doi:10.7280/D1NX1W) was calibrated against NFIP claims, which would make the check circular.", ""]
    (NOTES / "validation.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    say("wrote validation.csv, validation.md, validation_summary.json")


def pct_parcels_on_pre(summary: dict) -> float:
    return summary["pct_parcels_on_pre_harvey_panels"]


if __name__ == "__main__":
    main()
