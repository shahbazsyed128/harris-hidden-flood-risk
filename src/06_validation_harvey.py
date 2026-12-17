"""Hurricane Harvey validation (Task 8): does a hidden-risk flag built only from pre-2017 claims anticipate
where Harvey's flood-insurance claims came from?

Design (out-of-time; avoids using Harvey to predict Harvey)
  1. Claims are allocated to 2020 tracts exactly as in Phase 4 (src/04_join_risk.py: build_crosswalk and
     assign_claims are imported, not re-implemented).
  2. Baseline: claims with yearOfLoss < 2017 only -> pre-2017 claims per 1,000 residential parcels per tract ->
     claims trigger = tract has >= 50 residential parcels and a density >= the 75th percentile of such tracts
     (same rule as the main definition, src/common.py).
     Classification A (primary, no Harvey information): hidden risk = outside the SFHA AND pre-2017 claims trigger
     (the main definition, claims only, rebuilt from pre-2017 claims).
     Classification B: as A, OR the NRI flood rating is 'Very High' (the alternative definition). NRI v1.20 is a 2025
     product whose loss history may include Harvey, so B is not fully out-of-time and is reported second.
  3. Outcome: NFIP claims with floodEvent == "Hurricane Harvey" (OpenFEMA field, "Name given to a flooding
     catastrophe"), allocated to tracts with the same weights.
  4. Each Harvey claim is placed in one group:
       SFHA        floodZoneCurrent is an A or V zone ("Flood zone derived from the FIRM where the insured
                   property is currently located", OpenFEMA); i.e. the claim is inside today's SFHA
       hidden risk floodZoneCurrent is B, C or X and the claim's tract meets the trigger
       neither     floodZoneCurrent is B, C or X and the tract does not meet the trigger
       zone unknown / no tract   reported separately
     Rates use residential parcels as the denominator, limited to the housing stock as of 2017 (HCAD yr_impr
     <= 2017; the trigger uses the same parcels), with the parcel's FEMA class from today's NFHL (interior point): SFHA claims per 1,000 SFHA parcels; hidden-risk claims per 1,000 hidden-risk parcels;
     neither claims per 1,000 parcels that are outside the SFHA and not hidden risk.
  5. Uncertainty: 95% intervals from a cluster bootstrap over tracts (2,000 resamples, fixed seed).

Robustness rows: ratedFloodZone instead of floodZoneCurrent; residential-occupancy claims only; claims thresholds
P66.7 and P90; only tracts where >= 95% of residential parcels lie on FIRM panels that took effect before Harvey
(EFF_DATE < 2017-08-25, from S_FIRM_PAN in the NFHL); housing stock as of 2017 (trigger and rate denominators from
today's parcels, trigger and rates or rates only, and parcels of unknown year kept); the trigger built from claims before 2015 (no 2015 Memorial Day or 2016
Tax Day floods) or before 2010, with its Jaccard agreement with the pre-2017 trigger; a tract-level check that needs no claim flood zone (all
Harvey claims per 1,000 residential parcels in triggered vs other tracts, among tracts where most parcels are
outside the SFHA).

Parcel-level checks (independent of claims): (1) share of residential parcels inside the observed flood extent of
Copernicus EMS activation EMSR229 (AOI01 Houston, delineation v2, COSMO-SkyMed imagery of 2017-08-28), by group
(SFHA / pre-2017 hidden risk / neither, parcel classes by interior point), and within 100 m of it. Cluster bootstrap
over tracts as above. (2) Share of residential parcels inside the USGS Harvey inundation polygon for the San Jacinto
River basin (doi:10.5066/F7VH5N3N; built from surveyed high-water marks on a terrain model), among parcels inside
its mapped boundary (north Harris only). (3) Share of residential parcels within 250 m (500 m as sensitivity) of a
USGS STN Harvey high-water mark in Harris County. Both with and without parcels improved after 2017.

Outputs
  outputs/tables/validation.csv          one row per (variant, group)
  outputs/notes/validation.md            design, results, weaknesses
  outputs/validation_summary.json        headline figures (used by the paper figure)
  data/processed/harvey_capture_tracts.parquet   per-tract parcels, outside-SFHA Harvey claims and the pre-2017
                                                 score, read by src/09_capture_curve.py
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
USGS_ZIP = ROOT / "data" / "raw" / "usgs_harvey" / "San_Jacinto.zip"
HWM_JSON = ROOT / "data" / "raw" / "usgs_harvey" / "stn_hwms_harvey_harris.json"
HWM_RADII_M = (250, 500)  # parcel "near a Harvey high-water mark": 250 m primary, 500 m sensitivity
RESIDENTIAL_OCCUPANCY = [1, 2, 3, 11, 12, 13, 14, 15, 16]  # as in src/04_join_risk.py
PRIMARY = "A: pre-2017 claims trigger (primary)"
STOCK_LABELS = {"today": "A, today's parcels (trigger and rates include homes improved after 2017)",
                "today_rates": "A, today's parcels in the rates only (trigger as primary)",
                "unknown": "A, parcels of unknown year kept"}
EARLY_LABELS = {2015: "A, trigger from claims before 2015", 2010: "A, trigger from claims before 2010"}
CAPTURE_TRACTS = PROCESSED / "harvey_capture_tracts.parquet"   # per-tract inputs for src/09_capture_curve.py
t0 = time.time()


def say(m: str) -> None:
    print(f"[{time.time() - t0:5.0f}s] {m}", flush=True)


def stock_info(pr: pd.DataFrame, index: pd.Index) -> tuple[dict, dict[str, pd.DataFrame]]:
    """Residential parcels per 2020 tract (res_parcels, sfha_parcels by interior point) for three housing stocks:
    "2017" (HCAD yr_impr <= 2017; the primary denominator of the Harvey test), "2017_or_unknown" (also parcels with
    no yr_impr) and "today" (all parcels). pr: parcels_risk with LOWPARCELID, GEOID, class_point (file order)."""
    yr = pd.read_parquet(INTERIM / "parcels_res.parquet", columns=["LOWPARCELID", "yr_impr"])
    assert (yr.LOWPARCELID.values == pr.LOWPARCELID.values).all(), "parcel order mismatch (yr_impr)"
    yv = yr.yr_impr.astype(float).to_numpy()
    sf = (pr.class_point == "SFHA_100YR").to_numpy()

    def count(keep: np.ndarray) -> pd.DataFrame:
        d = pd.DataFrame({"GEOID": pr.GEOID.values, "sf": sf})[keep].groupby("GEOID")
        return pd.DataFrame({"res_parcels": d.size(), "sfha_parcels": d.sf.sum()}).reindex(index).fillna(0).astype(int)

    keep17 = yv <= BASE_YEAR
    stocks = {"2017": count(keep17), "2017_or_unknown": count(keep17 | np.isnan(yv)), "today": count(np.ones(len(yv), bool))}
    info = {"parcels": int(len(yv)), "parcels_2017": int(keep17.sum()), "missing_yr_impr": int(np.isnan(yv).sum()),
            "improved_after_2017": int((yv > BASE_YEAR).sum()),
            "pct_improved_after_2017": float(100 * (yv > BASE_YEAR).mean()),
            "improved_after_2017_outside_sfha": int(((yv > BASE_YEAR) & ~sf).sum()),
            "pct_outside_sfha_improved_after_2017": float(100 * ((yv > BASE_YEAR) & ~sf).sum() / (~sf).sum())}
    return info, stocks


def stock_tracts(which: str = "2017") -> pd.DataFrame:
    """Tract table (index GEOID; res_parcels, sfha_parcels) for a housing stock, for other scripts (policies, model)."""
    pr = pd.read_parquet(PROCESSED / "parcels_risk.parquet", columns=["LOWPARCELID", "GEOID", "class_point"])
    idx = pd.read_parquet(PROCESSED / "tracts_risk.parquet", columns=["GEOID"]).GEOID
    return stock_info(pr, pd.Index(idx, name="GEOID"))[1][which]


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


def parcel_groups(pr: pd.DataFrame, trig: pd.Series) -> np.ndarray:
    """SFHA / hidden risk / neither for each residential parcel (interior point class, tract trigger)."""
    t = trig.reindex(pr.GEOID.values).fillna(False).to_numpy()
    sfha = (pr.class_point == "SFHA_100YR").to_numpy()
    return np.where(sfha, "SFHA", np.where(t, "hidden risk", "neither"))


def parcel_rates(label: str, geoid: np.ndarray, group: np.ndarray, keep: np.ndarray, flag: np.ndarray,
                 rng) -> tuple[list[dict], dict]:
    """Flagged parcels per 1,000 residential parcels by group among `keep`, with a tract cluster bootstrap."""
    d = pd.DataFrame({"GEOID": geoid, "group": group})[keep].assign(f=flag[keep].astype(float), n=1.0)
    num = d.pivot_table(index="GEOID", columns="group", values="f", aggfunc="sum").fillna(0.0)
    den = d.pivot_table(index="GEOID", columns="group", values="n", aggfunc="sum").fillna(0.0)
    ci = boot_ci({g: num[g].to_numpy() for g in num}, {g: den[g].to_numpy() for g in num}, rng)
    rate = {g: 1000 * num[g].sum() / den[g].sum() for g in num}
    rows = []
    for g in ["SFHA", "hidden risk", "neither"]:
        rows.append({"variant": label, "group": g, "residential_parcels": float(den[g].sum()),
                     "parcels_flooded": float(num[g].sum()), "flooded_per_1000_parcels": rate[g],
                     "ci95_low": ci[g][0], "ci95_high": ci[g][1]})
    ratio = rate["hidden risk"] / rate["neither"]
    rows.append({"variant": label, "group": "ratio hidden / neither", "flooded_per_1000_parcels": ratio,
                 "ci95_low": ci["ratio_hidden_neither"][0], "ci95_high": ci["ratio_hidden_neither"][1]})
    say(f"{label}: hidden {rate['hidden risk']:.1f} vs neither {rate['neither']:.1f} per 1,000 (ratio {ratio:.2f}, "
        f"95% CI {ci['ratio_hidden_neither'][0]:.2f}-{ci['ratio_hidden_neither'][1]:.2f}); SFHA {rate['SFHA']:.1f}")
    return rows, {"rate_sfha": rate["SFHA"], "rate_hidden": rate["hidden risk"], "rate_neither": rate["neither"],
                  "ratio_hidden_neither": ratio, "ratio_ci95": [float(v) for v in ci["ratio_hidden_neither"]],
                  "pct_all_parcels": float(100 * flag[keep].mean()), "parcels": int(keep.sum()),
                  "parcels_flagged": int(flag[keep].sum())}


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
    group = parcel_groups(pr, trig)
    df = pd.DataFrame({"GEOID": pr.GEOID.values, "group": group})[covered]
    rows, summ = [], {"parcels_covered": int(covered.sum()), "parcels_total": int(len(points)),
                      "flood_area_km2": round(float(flood.area.sum()) / 1e6, 1)}
    summ["pct_inside_improved_after_2017"] = float(100 * (~old[inside["inside"]]).mean())
    summ["pct_all_improved_after_2017"] = float(100 * (~old).mean())
    summ["parcels_inside_pre2018"] = int((inside["inside"] & old & covered).sum())
    runs = list(inside.items()) + [(f"inside, yr_impr <= {BASE_YEAR}", inside["inside"])]
    for name, m in runs:
        keep = covered & old if "yr_impr" in name else covered
        r, summ[name] = parcel_rates(f"Copernicus EMSR229 extent, parcel {name} (no claims used)",
                                     pr.GEOID.values, group, keep, m, rng)
        rows += r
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


def usgs_check(points: gpd.GeoDataFrame, pr: pd.DataFrame, trig: pd.Series, rng) -> tuple[list[dict], dict]:
    """USGS checks (no claims used): (1) parcels inside the USGS San Jacinto basin Harvey inundation polygon,
    among parcels inside its mapped boundary; (2) parcels within HWM_RADII_M of a USGS STN Harvey high-water mark."""
    src = f"/vsizip/{USGS_ZIP.as_posix()}/San_Jacinto/"
    poly = pyogrio.read_dataframe(src + "sj_final.shp").to_crs(points.crs)
    bndy = pyogrio.read_dataframe(src + "sj_bndy.shp").to_crs(points.crs)
    x, y = points.geometry.x.to_numpy(), points.geometry.y.to_numpy()
    covered = shapely.contains_xy(bndy.union_all(), x, y)
    inside = shapely.contains_xy(poly.union_all(), x, y)
    yr = pd.read_parquet(INTERIM / "parcels_res.parquet", columns=["LOWPARCELID", "yr_impr"])
    assert (yr.LOWPARCELID.values == pr.LOWPARCELID.values).all(), "parcel order mismatch (yr_impr)"
    old = (yr.yr_impr.fillna(9999) <= BASE_YEAR).to_numpy()
    group = parcel_groups(pr, trig)
    g = pr.GEOID.values
    rows = []
    summ = {"parcels_in_boundary": int(covered.sum()), "parcels_total": int(len(points)),
            "parcels_inside_polygon": int((inside & covered).sum()),
            "pct_inside_improved_after_2017": float(100 * (~old[inside & covered]).mean()),
            "pct_boundary_improved_after_2017": float(100 * (~old[covered]).mean()),
            "boundary_groups": {k: int(v) for k, v in pd.Series(group[covered]).value_counts().items()},
            "tracts_in_boundary": int(pd.Series(g[covered]).nunique()),
            "triggered_tracts_in_boundary": int(trig.reindex(pd.unique(g[covered])).fillna(False).sum())}
    for name, keep in [("inside", covered), (f"inside, yr_impr <= {BASE_YEAR}", covered & old)]:
        r, summ[name] = parcel_rates(f"USGS San Jacinto inundation polygon, parcel {name} (mapped boundary only; "
                                     "no claims used)", g, group, keep, inside, rng)
        rows += r
    h = pd.DataFrame(json.loads(HWM_JSON.read_text(encoding="utf-8")))
    h = h[h.event_id.eq(180) & h.county_name.eq("Harris County")].dropna(subset=["latitude", "longitude"])
    hp = gpd.GeoSeries(gpd.points_from_xy(h.longitude, h.latitude), crs=4326).to_crs(points.crs)
    summ["hwms"] = int(len(h))
    summ["hwm_quality"] = {k: int(v) for k, v in h.hwm_quality_name.value_counts().items()}
    tree = shapely.STRtree(hp.to_numpy())
    dist = np.full(len(points), np.inf)
    idx, d = tree.query_nearest(points.geometry.to_numpy(), return_distance=True, all_matches=False)
    dist[idx[0]] = d
    all_ = np.ones(len(points), bool)
    for rad in HWM_RADII_M:
        near = dist <= rad
        for name, keep in [(f"within {rad} m", all_), (f"within {rad} m, yr_impr <= {BASE_YEAR}", old)]:
            r, summ[f"hwm {name}"] = parcel_rates(f"USGS STN Harvey high-water marks, parcel {name} (no claims used)",
                                                  g, group, keep, near, rng)
            rows += r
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

    # tract tables. Primary: the housing stock as of 2017, i.e. residential parcels whose HCAD yr_impr (year improved)
    # is 2017 or earlier (unknown year dropped), by today's FEMA class. Today's parcels are a robustness row.
    tr_today = tracts[["res_parcels", "sfha_parcels", "nri_flood_rating", "claims_all_per1k"]].copy()
    yr_info, stocks = stock_info(pr, tr_today.index)
    tr = tr_today.copy()
    tr[["res_parcels", "sfha_parcels"]] = stocks["2017"]
    tr_unknown = tr_today.copy()
    tr_unknown[["res_parcels", "sfha_parcels"]] = stocks["2017_or_unknown"]
    assert (stocks["today"].res_parcels == tr_today.res_parcels).all(), "parcel counts by tract differ from tracts_risk"
    pre_w = pre.groupby("GEOID").w.sum()

    def per1k(t: pd.DataFrame, w_: pd.Series) -> pd.Series:
        return pd.Series(np.where(t.res_parcels > 0, 1000 * w_.reindex(t.index).fillna(0)
                                  / t.res_parcels.replace(0, np.nan), np.nan), index=t.index)

    def trig_on(t: pd.DataFrame, rate: pd.Series, q: float = Q_MAIN) -> tuple[pd.Series, float]:
        el = t.res_parcels >= MIN_PARCELS
        thr = float(rate[el].quantile(q))
        return el & (rate >= thr), thr

    def jaccard(a: pd.Series, b: pd.Series) -> float:
        return float((a & b).sum() / max(1, (a | b).sum()))

    tr["pre_per1k"] = per1k(tr, pre_w)
    elig = tr.res_parcels >= MIN_PARCELS
    nri = tr.nri_flood_rating.map({r: i for i, r in enumerate(NRI_ORDER)}) >= NRI_ORDER.index(NRI_MIN)
    trig_pre, thr_pre = trig_on(tr, tr.pre_per1k)
    # the map's all-years trigger, exactly as published (today's parcels)
    trig_all, thr_all = trig_on(tr_today, tr_today.claims_all_per1k)
    agree = int((trig_pre & trig_all).sum()), int((trig_pre | trig_all).sum())
    # today's parcels (trigger and rates), and parcels of unknown year kept
    trig_today, thr_today = trig_on(tr_today, per1k(tr_today, pre_w))
    trig_unknown, thr_unknown = trig_on(tr_unknown, per1k(tr_unknown, pre_w))
    alt_stock = {"today": {"threshold_per1k": thr_today, "tracts": int(trig_today.sum()),
                           "jaccard_with_primary": jaccard(trig_today, trig_pre)},
                 "2017_or_unknown": {"threshold_per1k": thr_unknown, "tracts": int(trig_unknown.sum()),
                                     "jaccard_with_primary": jaccard(trig_unknown, trig_pre)}}
    say(f"primary stock (yr_impr <= {BASE_YEAR}): {yr_info['parcels_2017']:,} parcels; threshold {thr_pre:.1f}, "
        f"{int(trig_pre.sum())} tracts; today's parcels: threshold {thr_today:.1f}, {int(trig_today.sum())} tracts, "
        f"Jaccard {alt_stock['today']['jaccard_with_primary']:.3f}")

    # Persistence: trigger from older claims only (before 2015 leaves out the 2015 Memorial Day and 2016 Tax Day
    # floods; before 2010 also leaves out 2010-2014), same rule otherwise.
    early = {}
    for yr_end in (2015, 2010):
        e = cl[cl.yearOfLoss < yr_end]
        t_e, thr_e = trig_on(tr, per1k(tr, e.groupby("GEOID").w.sum()))
        early[yr_end] = {"trig": t_e, "threshold_per1k": thr_e, "claims": int((claims.yearOfLoss < yr_end).sum()),
                         "claims_allocated": float(e.w.sum()), "tracts": int(t_e.sum()),
                         "jaccard_with_pre2017": jaccard(t_e, trig_pre)}
        say(f"trigger from claims before {yr_end}: {early[yr_end]['claims']:,} claims, threshold {thr_e:.1f}, "
            f"{int(t_e.sum())} tracts, Jaccard with pre-2017 trigger {early[yr_end]['jaccard_with_pre2017']:.3f}")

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
    # (label, trigger, claims, zone column, tract mask, tract table)
    specs = [
        (PRIMARY, trig_pre, hv, "floodZoneCurrent", None, tr),
        (f"B: pre-2017 claims OR NRI {NRI_MIN}", trig_pre | nri, hv, "floodZoneCurrent", None, tr),
        ("A, zone = ratedFloodZone", trig_pre, hv, "ratedFloodZone", None, tr),
        ("A, residential-occupancy claims only", trig_pre, hv_res, "floodZoneCurrent", None, tr),
        ("A, threshold P66.7", trig_on(tr, tr.pre_per1k, 2 / 3)[0], hv, "floodZoneCurrent", None, tr),
        ("A, threshold P90", trig_on(tr, tr.pre_per1k, 0.90)[0], hv, "floodZoneCurrent", None, tr),
        (f"A, tracts with >= {PRE_PANEL_MIN:.0%} of parcels on pre-Harvey FIRM panels", trig_pre, hv,
         "floodZoneCurrent", pre_panel_tract, tr),
        (STOCK_LABELS["today"], trig_today, hv, "floodZoneCurrent", None, tr_today),
        (STOCK_LABELS["today_rates"], trig_pre, hv, "floodZoneCurrent", None, tr_today),
        (STOCK_LABELS["unknown"], trig_unknown, hv, "floodZoneCurrent", None, tr_unknown),
        (EARLY_LABELS[2015], early[2015]["trig"], hv, "floodZoneCurrent", None, tr),
        (EARLY_LABELS[2010], early[2010]["trig"], hv, "floodZoneCurrent", None, tr),
        ("Reference (circular): all-years claims trigger, as on the map", trig_all, hv, "floodZoneCurrent", None, tr),
    ]
    for label, trig, c, zc, mask, t_use in specs:
        r, s = evaluate(label, t_use, trig, c, zc, rng, mask)
        s["jaccard_with_pre2017"] = jaccard(trig.reindex(tr.index).fillna(False).astype(bool), trig_pre)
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
    say("USGS checks: San Jacinto inundation polygon and STN high-water marks")
    usgs_rows, usgs = usgs_check(points, pr, trig_pre, rng)
    rows += usgs_rows

    top_pre = (claims[claims.yearOfLoss < BASE_YEAR].floodEvent.fillna("(no event name)").value_counts().head(3))
    top_pre_txt = "; ".join(f"{k} ({v:,} claims)" for k, v in top_pre.items())
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "validation.csv", index=False, float_format="%.6f")
    prim = summ[0]
    unassigned = n_harvey_all - hv.w.sum()
    summary = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "harvey_claims_total": n_harvey_all, "harvey_claims_allocated": round(float(hv.w.sum()), 1),
        "harvey_claims_unassigned": round(float(unassigned), 1),
        "baseline": f"yearOfLoss < {BASE_YEAR}", "pre2017_threshold_per1k": round(thr_pre, 1),
        "allyears_threshold_per1k": round(thr_all, 1),
        "tracts_triggered_pre2017": int(trig_pre.sum()), "tracts_triggered_allyears": int(trig_all.sum()),
        "tracts_triggered_pre2017_geoids": sorted(trig_pre.index[trig_pre].astype(str)),
        "trigger_jaccard_pre_vs_allyears": round(agree[0] / agree[1], 3),
        "pct_parcels_on_pre_harvey_panels": round(pct_parcels_pre_panel, 1),
        "variants": summ,
        "extent_check": ext,
        "usgs_check": usgs,
        "yr_impr": yr_info,
        "primary_stock": f"residential parcels with HCAD yr_impr <= {BASE_YEAR} (unknown year dropped)",
        "alternative_stock": alt_stock,
        "early_trigger": {str(k): {kk: vv for kk, vv in v.items() if kk != "trig"} for k, v in early.items()},
    }
    # per-tract inputs for the capture curves (src/09_capture_curve.py): outside-SFHA parcels and Harvey claims
    # outside the SFHA by floodZoneCurrent (the primary placement rule)
    hv_out = hv[zone_group(hv.floodZoneCurrent) == "outside"].groupby("GEOID").w.sum()
    pd.DataFrame({"GEOID": tr.index, "res_parcels": tr.res_parcels.values, "sfha_parcels": tr.sfha_parcels.values,
                  "non_sfha_parcels": (tr.res_parcels - tr.sfha_parcels).values,
                  "harvey_claims_outside_sfha": hv_out.reindex(tr.index).fillna(0).values,
                  "pre_per1k": tr.pre_per1k.values, "eligible": elig.values, "trig_pre2017": trig_pre.values}
                 ).to_parquet(CAPTURE_TRACTS, index=False)
    (ROOT / "outputs" / "validation_summary.json").write_text(json.dumps(summary, indent=1, default=float) + "\n",
                                                              encoding="utf-8")

    # ---------------------------------------------------------------- note
    def tab(variant: str) -> list[str]:
        d = out[out.variant == variant][["group", "harvey_claims", "pct_of_harvey_claims", "residential_parcels",
                                          "claims_per_1000_parcels", "ci95_low", "ci95_high"]]
        return md_table(d)
    u = usgs
    usgs_in, usgs_old = u["inside"], u[f"inside, yr_impr <= {BASE_YEAR}"]
    hwm1, hwm2 = u[f"hwm within {HWM_RADII_M[0]} m"], u[f"hwm within {HWM_RADII_M[1]} m"]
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
         f"75th percentile of such tracts (**{thr_pre:.1f}**; the all-years threshold used on the map is {thr_all:.1f}). "
         f"**Housing stock as of {BASE_YEAR}:** the residential parcels in the trigger and in every rate are those whose "
         f"HCAD `yr_impr` (year improved) is {BASE_YEAR} or earlier ({yr_info['parcels_2017']:,} of "
         f"{yr_info['parcels']:,}; parcels with no `yr_impr` dropped); today's parcels are a robustness row.",
         "- **Classification A (primary):** hidden risk = outside the SFHA and the pre-2017 claims trigger. "
         f"**Classification B:** A or NRI flood rating '{NRI_MIN}' (the alternative definition; NRI v1.20 may include Harvey in its loss history, "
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
         "## USGS checks: high-water-mark inundation polygon and high-water marks (no claims used)", "",
         "Source: U.S. Geological Survey, Watson and others (2018), doi:10.5066/F7VH5N3N: the flood inundation polygon "
         "for the San Jacinto River basin, made by adding the surveyed height of each high-water mark above ground to "
         "a terrain model and mapping the resulting water surface (flood of 2017-08-25 to 2017-09-01). It covers the "
         "West and East Forks of the San Jacinto River, Cypress, Spring and Luce creeks/bayous and Lake Houston, i.e. "
         f"north Harris County only. {u['parcels_in_boundary']:,} residential parcels in {u['tracts_in_boundary']} "
         f"tracts ({u['triggered_tracts_in_boundary']} meeting the pre-2017 trigger) lie inside its mapped boundary "
         f"(SFHA {u['boundary_groups'].get('SFHA', 0):,}; hidden risk {u['boundary_groups'].get('hidden risk', 0):,}; "
         f"neither {u['boundary_groups'].get('neither', 0):,}), and the comparison is limited to them. Second, the "
         f"{u['hwms']} USGS Short-Term Network (STN) high-water marks for Harvey (event 180) in Harris County, from "
         "the USGS Water Data STN services API: share of residential parcels within "
         f"{HWM_RADII_M[0]} m (primary) or {HWM_RADII_M[1]} m of a mark, county-wide.", ""] + md_table(
             out[out.variant.str.startswith("USGS")][["variant", "group", "residential_parcels", "parcels_flooded",
                                                      "flooded_per_1000_parcels", "ci95_low", "ci95_high"]]) + [
         f"Inside the USGS mapped boundary, {usgs_in['rate_hidden']:.1f} per 1,000 hidden-risk parcels were inside the "
         f"inundation polygon vs {usgs_in['rate_neither']:.1f} per 1,000 other parcels outside the SFHA: a ratio of "
         f"**{usgs_in['ratio_hidden_neither']:.2f}** (95% CI {usgs_in['ratio_ci95'][0]:.2f}-"
         f"{usgs_in['ratio_ci95'][1]:.2f}); SFHA parcels {usgs_in['rate_sfha']:.1f}. Restricted to parcels with "
         f"`yr_impr` {BASE_YEAR} or earlier: {usgs_old['ratio_hidden_neither']:.2f} ({usgs_old['ratio_ci95'][0]:.2f}-"
         f"{usgs_old['ratio_ci95'][1]:.2f}). Unlike the radar layer, this polygon is drawn from water levels on the "
         f"ground, so it includes flooding between buildings; {u['pct_inside_improved_after_2017']:.1f}% of parcels "
         f"inside it were improved after {BASE_YEAR} (whole boundary: {u['pct_boundary_improved_after_2017']:.1f}%). "
         f"County-wide, hidden-risk parcels were within {HWM_RADII_M[0]} m of a Harvey high-water mark "
         f"{hwm1['ratio_hidden_neither']:.2f} times as often as other parcels outside the SFHA "
         f"({hwm1['ratio_ci95'][0]:.2f}-{hwm1['ratio_ci95'][1]:.2f}); within {HWM_RADII_M[1]} m, "
         f"{hwm2['ratio_hidden_neither']:.2f} ({hwm2['ratio_ci95'][0]:.2f}-{hwm2['ratio_ci95'][1]:.2f}).", "",
         "Limits: the polygon is an interpolation between marks along the mapped streams, and it uses a terrain model, "
         "as do FEMA flood studies, so agreement with the SFHA is expected; it covers one basin, with few hidden-risk "
         "parcels, hence the wide interval. High-water marks are placed where field crews found clear evidence of "
         "flooding that could be surveyed, so their locations are not a random sample "
         "of flooded places; the high-water-mark rows show that hidden-risk parcels lie closer to recorded Harvey "
         "flooding, not that they flooded.", "",
         "## Housing stock as of 2017 and older claims only", "",
         f"HCAD `yr_impr` (year improved) is missing for {yr_info['missing_yr_impr']:,} of {yr_info['parcels']:,} "
         f"residential parcels; {yr_info['improved_after_2017']:,} ({yr_info['pct_improved_after_2017']:.1f}%) were "
         f"improved after {BASE_YEAR} ({yr_info['pct_outside_sfha_improved_after_2017']:.1f}% of parcels outside the "
         "SFHA). The primary test uses the parcels improved by 2017. With today's parcels instead (trigger and rates) "
         f"the threshold is {alt_stock['today']['threshold_per1k']:.1f} and {alt_stock['today']['tracts']} tracts meet "
         f"it (Jaccard agreement with the primary trigger {alt_stock['today']['jaccard_with_primary']:.3f}); keeping "
         f"parcels of unknown year: {alt_stock['2017_or_unknown']['tracts']} tracts, Jaccard "
         f"{alt_stock['2017_or_unknown']['jaccard_with_primary']:.3f}. `yr_impr` may record a rebuild or major "
         "remodel rather than the original construction, so a home that stood during Harvey can be dropped; "
         "demolished homes are not in today's parcels at all.", "",
         f"Older claims only: {early[2015]['claims']:,} claims before 2015 (threshold "
         f"{early[2015]['threshold_per1k']:.1f}, {early[2015]['tracts']} tracts, Jaccard with the pre-2017 trigger "
         f"{early[2015]['jaccard_with_pre2017']:.3f}); {early[2010]['claims']:,} claims before 2010 (threshold "
         f"{early[2010]['threshold_per1k']:.1f}, {early[2010]['tracts']} tracts, Jaccard "
         f"{early[2010]['jaccard_with_pre2017']:.3f}). Rate ratios: table above.", "",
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
         "- **Housing stock.** The 2026 HCAD inventory, limited to parcels whose `yr_impr` is 2017 or earlier; `yr_impr` "
         "may record a later rebuild, and demolished homes are missing.",
         f"- **Repeat flooding.** The baseline contains earlier events (largest by claims: {top_pre_txt}); "
         "part of the signal is that the same places flood repeatedly, which is the premise of the method but means "
         "this is not a test on new territory.",
         "- **Zone field.** `floodZoneCurrent` is missing or undetermined for some claims (group 'zone unknown'); "
         "the `ratedFloodZone` variant shows the effect of using the map the policy was rated on instead.",
         "- **Flood extent.** Two claims-independent outcomes are used: the Copernicus EMSR229 radar delineation, "
         "which under-detects urban and canopy flooding, and the USGS San Jacinto basin inundation polygon and STN "
         "high-water marks, which cover north Harris (polygon) or are not randomly placed (marks); see above. Modeled "
         "Harvey depth grids were not used; the 3 m PRIMo hindcast for Harris County (doi:10.7280/D1NX1W) had its "
         "forecasts evaluated against FEMA damage claims (Schubert et al. 2022, doi:10.1029/2021WR031279), so it is "
         "not fully independent of the claims record.", ""]
    (NOTES / "validation.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    say("wrote validation.csv, validation.md, validation_summary.json")


def pct_parcels_on_pre(summary: dict) -> float:
    return summary["pct_parcels_on_pre_harvey_panels"]


if __name__ == "__main__":
    main()
