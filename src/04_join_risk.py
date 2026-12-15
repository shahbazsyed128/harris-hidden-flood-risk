"""Phase 4 - tract-level NFIP claims history and NRI flood ratings, attached to every parcel.

Claims -> 2020 tracts
  tract ID = first 11 digits of censusGeoid (a 12-digit block group). The vintage of these IDs is mixed
  and undocumented, so:
    * ID only in the 2020 tract list            -> assigned to that 2020 tract (weight 1)
    * ID in the 2010 list (incl. IDs in both)   -> treated as 2010 and allocated to the 2020 tracts it
      overlaps, weighted by the share of the 2010 tract's residential parcels (interior points) in each
      2020 tract; if a 2010 tract has no residential parcels, Census land-area overlap is used instead
    * no / unknown ID                            -> unassigned (reported)
  Allocated claim counts are therefore fractional (expected counts).

Tract metrics (2020 tracts)
  claims_all, claims_2000p (yearOfLoss >= 2000), claims per 1,000 residential parcels, total building
  payment (amountPaidOnBuildingClaim, all values incl. negative re-issues), weighted median building
  payment over claims with a positive payment; the same for residential-occupancy claims only (res_*).
  Residential occupancy codes from the OpenFEMA NfipClaims v3 data dictionary.

NRI v1.20: IFLD_* (Inland Flooding; formerly Riverine) and CFLD_* (Coastal Flooding) scores and ratings;
nri_flood_rating = the higher of the two ratings.

Outputs
  data/processed/tracts_risk.parquet        2020 tracts with all metrics (GeoParquet, EPSG:3081)
  data/processed/parcels_risk.parquet       one row per residential parcel: FEMA classes + tract metrics
  outputs/tables/phase4_tract_metrics.csv   tract metrics without geometry
  outputs/tables/phase4_claims_assignment.csv
  outputs/notes/phase4_join_risk.md
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "outputs" / "tables"
NOTES = ROOT / "outputs" / "notes"

RESIDENTIAL_OCCUPANCY = [1, 2, 3, 11, 12, 13, 14, 15, 16]  # OpenFEMA NfipClaims v3 dictionary
SINCE_YEAR = 2000
RATING_ORDER = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]
SAME_TRACT_MIN = 0.95  # share of a 2010 tract's parcels in the same-ID 2020 tract to call it "unchanged"
t0 = time.time()


def say(msg: str) -> None:
    print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    if len(values) == 0 or weights.sum() <= 0:
        return np.nan
    o = np.argsort(values)
    v, w = values[o], weights[o]
    cw = np.cumsum(w)
    return float(v[np.searchsorted(cw, 0.5 * cw[-1])])


def rating_rank(s: pd.Series) -> pd.Series:
    return s.map({r: i for i, r in enumerate(RATING_ORDER)})  # "No Rating" etc. -> NaN


# ---------------------------------------------------------------------------- crosswalk
def build_crosswalk(points: gpd.GeoDataFrame, t10: gpd.GeoDataFrame, t20: gpd.GeoDataFrame,
                    rel: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Return (2010 tract -> 2020 tract weights, 2020 tract of each parcel)."""
    p20 = gpd.sjoin(points[["geometry"]], t20[["GEOID", "geometry"]], how="left", predicate="within")
    p10 = gpd.sjoin(points[["geometry"]], t10[["GEOID10", "geometry"]], how="left", predicate="within")
    p20 = p20[~p20.index.duplicated()]
    p10 = p10[~p10.index.duplicated()]
    say(f"parcels without a 2020 tract: {p20.GEOID.isna().sum():,}; without a 2010 tract: {p10.GEOID10.isna().sum():,}")
    pairs = pd.DataFrame({"g10": p10.GEOID10.values, "g20": p20.GEOID.values}).dropna()
    w = pairs.value_counts().rename("n").reset_index()
    w["weight"] = w.n / w.groupby("g10").n.transform("sum")
    w["basis"] = "residential parcels"

    # fallback: 2010 tracts with no residential parcels -> Census land-area overlap
    missing = set(t10.GEOID10) - set(w.g10)
    r = rel[rel.GEOID_TRACT_10.isin(missing) & (rel.AREALAND_PART > 0)].copy()
    r["weight"] = r.AREALAND_PART / r.groupby("GEOID_TRACT_10").AREALAND_PART.transform("sum")
    r = r.rename(columns={"GEOID_TRACT_10": "g10", "GEOID_TRACT_20": "g20"})[["g10", "g20", "weight"]]
    r["n"], r["basis"] = 0, "land area (no residential parcels)"
    w = pd.concat([w, r], ignore_index=True)
    say(f"crosswalk: {w.g10.nunique()} 2010 tracts -> {w.g20.nunique()} 2020 tracts "
        f"({len(missing)} via land area)")
    return w, p20.GEOID.reindex(points.index)


def assign_claims(claims: pd.DataFrame, w: pd.DataFrame, ids10: set, ids20: set,
                  summary_path=TABLES / "phase4_claims_assignment.csv") -> tuple[pd.DataFrame, dict]:
    """Place records with a block-group censusGeoid in 2020 tracts (weight w). Also used for NFIP policies
    (src/06_policies.py), which pass summary_path=None so the Phase 4 table is not overwritten."""
    c = claims.copy()
    c["tract_raw"] = c.censusGeoid.astype("string").str[:11]
    in10, in20 = c.tract_raw.isin(ids10), c.tract_raw.isin(ids20)
    unchanged = w[(w.g10 == w.g20) & (w.weight >= SAME_TRACT_MIN)].g10
    c["route"] = np.select(
        [c.tract_raw.isna(), in20 & ~in10, in10 & in20 & c.tract_raw.isin(unchanged), in10],
        ["no censusGeoid", "2020-only ID", "ID in both vintages, tract unchanged", "2010 ID (allocated)"],
        "ID not a Harris tract")
    both_changed = int((in10 & in20 & ~c.tract_raw.isin(unchanged)).sum())

    direct = c[c.route == "2020-only ID"].assign(GEOID=lambda d: d.tract_raw, w=1.0)
    alloc = c[c.route.isin(["ID in both vintages, tract unchanged", "2010 ID (allocated)"])].merge(
        w[["g10", "g20", "weight"]], left_on="tract_raw", right_on="g10", how="inner"
    ).rename(columns={"g20": "GEOID", "weight": "w"}).drop(columns="g10")
    out = pd.concat([direct, alloc], ignore_index=True)

    summary = c.route.value_counts().rename_axis("route").reset_index(name="claims")
    if summary_path is not None:
        summary.to_csv(summary_path, index=False)
    stats = {"claims": len(c), "assigned_weight": float(out.w.sum()),
             "unassigned": int(c.route.isin(["no censusGeoid", "ID not a Harris tract"]).sum()),
             "both_vintages_changed_tract": both_changed, "routes": summary}
    say(f"records assigned (sum of weights): {out.w.sum():,.1f} of {len(c):,}")
    return out, stats


def tract_claim_metrics(cl: pd.DataFrame, prefix: str) -> pd.DataFrame:
    cl = cl.assign(paid=cl.amountPaidOnBuildingClaim.fillna(0.0))
    g = cl.groupby("GEOID")
    m = pd.DataFrame({
        f"{prefix}claims_all": g.w.sum(),
        f"{prefix}claims_{SINCE_YEAR}p": cl[cl.yearOfLoss >= SINCE_YEAR].groupby("GEOID").w.sum(),
        f"{prefix}bldg_paid_total": (cl.paid * cl.w).groupby(cl.GEOID).sum(),
    })
    pos = cl[cl.paid > 0]
    m[f"{prefix}bldg_paid_median"] = pos.groupby("GEOID").apply(
        lambda d: weighted_median(d.paid.to_numpy(), d.w.to_numpy()), include_groups=False)
    return m


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    t20 = gpd.read_parquet(INTERIM / "tracts2020.parquet")
    t10 = gpd.read_parquet(INTERIM / "tracts2010.parquet")
    rel = pd.read_parquet(INTERIM / "tract_rel_2010_2020.parquet")
    nri = pd.read_parquet(INTERIM / "nri_harris.parquet")
    claims = pd.read_parquet(INTERIM / "nfip_harris.parquet")
    # money fields are parquet DECIMAL (Python Decimal objects); convert for arithmetic
    for c in ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim", "netBuildingPaymentAmount",
              "buildingDamageAmount", "yearOfLoss", "occupancyType"]:
        claims[c] = pd.to_numeric(claims[c].astype("object"), errors="coerce").astype(float)
    points = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "n_res_accounts", "geometry"])
    fema = pd.read_parquet(PROCESSED / "parcel_fema.parquet")
    assert (fema.LOWPARCELID.values == points.LOWPARCELID.values).all(), "parcel order mismatch"

    # --- crosswalk and claim assignment
    w, parcel_tract = build_crosswalk(points, t10, t20, rel)
    cl, stats = assign_claims(claims, w, set(t10.GEOID10), set(t20.GEOID))
    cl["is_res"] = cl.occupancyType.isin(RESIDENTIAL_OCCUPANCY)

    # --- parcels per tract (and FEMA class mix)
    par = fema.assign(GEOID=parcel_tract.values)
    pt = par.groupby("GEOID").agg(res_parcels=("LOWPARCELID", "size"), res_accounts=("n_res_accounts", "sum"),
                                  sfha_parcels=("class_point", lambda s: int((s == "SFHA_100YR").sum())),
                                  z500_parcels=("class_point", lambda s: int((s == "ZONE_500YR").sum())))
    pt["share_non_sfha"] = 1 - pt.sfha_parcels / pt.res_parcels

    # --- tract metrics
    tm = t20[["GEOID", "ALAND", "AWATER", "geometry"]].set_index("GEOID")
    tm = tm.join(pt).join(tract_claim_metrics(cl, "")).join(tract_claim_metrics(cl[cl.is_res], "res_"))
    count_cols = [c for c in tm.columns if "claims_" in c or "paid_total" in c]
    tm[count_cols] = tm[count_cols].fillna(0.0)
    tm[["res_parcels", "res_accounts", "sfha_parcels", "z500_parcels"]] = (
        tm[["res_parcels", "res_accounts", "sfha_parcels", "z500_parcels"]].fillna(0).astype(int))
    for pre in ("", "res_"):
        for per in ("all", f"{SINCE_YEAR}p"):
            tm[f"{pre}claims_{per}_per1k"] = np.where(tm.res_parcels > 0,
                                                      1000 * tm[f"{pre}claims_{per}"] / tm.res_parcels, np.nan)

    # --- NRI
    nri_cols = ["IFLD_RISKS", "IFLD_RISKR", "CFLD_RISKS", "CFLD_RISKR", "IFLD_EALB", "CFLD_EALB",
                "RISK_SCORE", "RISK_RATNG", "NRI_VER"]
    tm = tm.join(nri.set_index("TRACTFIPS")[nri_cols])
    ri, rc = rating_rank(tm.IFLD_RISKR), rating_rank(tm.CFLD_RISKR)
    best = pd.concat([ri, rc], axis=1).max(axis=1)
    tm["nri_flood_rank"] = best
    tm["nri_flood_rating"] = best.map(dict(enumerate(RATING_ORDER)))
    tm["nri_flood_source"] = np.select([rc > ri.fillna(-1), ri.notna()], ["Coastal", "Inland"], "none")
    missing_nri = int(tm.IFLD_RISKR.isna().sum())

    tm = gpd.GeoDataFrame(tm.reset_index(), geometry="geometry", crs=t20.crs)
    tm.to_parquet(PROCESSED / "tracts_risk.parquet", index=False, compression="zstd")
    tm.drop(columns="geometry").to_csv(TABLES / "phase4_tract_metrics.csv", index=False, float_format="%.4f")
    say(f"wrote tracts_risk.parquet ({len(tm)} tracts)")

    # --- attach to parcels
    keep = ["GEOID", "res_parcels", "share_non_sfha", "claims_all", "claims_2000p", "claims_all_per1k",
            "claims_2000p_per1k", "res_claims_all_per1k", "res_claims_2000p_per1k", "bldg_paid_total",
            "bldg_paid_median", "IFLD_RISKS", "IFLD_RISKR", "CFLD_RISKS", "CFLD_RISKR",
            "nri_flood_rank", "nri_flood_rating", "nri_flood_source"]
    pr = par.merge(tm[keep], on="GEOID", how="left")
    no_tract = int(pr.GEOID.isna().sum())
    pr.to_parquet(PROCESSED / "parcels_risk.parquet", index=False, compression="zstd")
    say(f"wrote parcels_risk.parquet ({len(pr):,} parcels; {no_tract} without tract)")

    # --- report
    has = tm[tm.res_parcels > 0]
    desc = has[["claims_all", "claims_2000p", "claims_all_per1k", "claims_2000p_per1k",
                "bldg_paid_total", "bldg_paid_median"]].describe(percentiles=[.25, .5, .75, .9]).T.round(1).rename_axis("metric")
    rate_ct = pd.DataFrame({
        "Inland (IFLD_RISKR)": tm.IFLD_RISKR.value_counts(),
        "Coastal (CFLD_RISKR)": tm.CFLD_RISKR.value_counts(),
        "Combined (higher of the two)": tm.nri_flood_rating.value_counts()}).fillna(0).astype(int)
    rate_ct = rate_ct.reindex([r for r in RATING_ORDER[::-1]] +
                              [r for r in rate_ct.index if r not in RATING_ORDER]).rename_axis("rating")
    total_paid = claims.amountPaidOnBuildingClaim.fillna(0).sum()
    alloc_paid = (cl.amountPaidOnBuildingClaim.fillna(0) * cl.w).sum()

    def md(df: pd.DataFrame, index=True) -> list[str]:
        d = df.reset_index() if index else df
        out = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
        out += ["| " + " | ".join(f"{v:,}" if isinstance(v, (int, np.integer)) else
                                  (f"{v:,.1f}" if isinstance(v, float) else str(v)) for v in r) + " |"
                for r in d.itertuples(index=False)]
        return out + [""]

    L = ["# Phase 4 - tract-level claims and NRI joined to parcels", ""]
    if not src["official"]:
        L += ["> **PROVISIONAL** where FEMA zone classes are used (share of non-SFHA parcels per tract): "
              "the NFHL is the development fallback. Claims and NRI metrics do not depend on the NFHL.", ""]
    L += ["## Claims assigned to 2020 tracts", "",
          f"Harris County claims: {stats['claims']:,}. Assigned (sum of allocation weights): "
          f"{stats['assigned_weight']:,.1f} ({stats['assigned_weight'] / stats['claims']:.2%}). "
          f"Unassigned: {stats['unassigned']:,}. Building payments assigned: ${alloc_paid:,.0f} of "
          f"${total_paid:,.0f} ({alloc_paid / total_paid:.2%}).", "",
          f"IDs present in both vintages whose 2010 tract was split or changed (< {SAME_TRACT_MIN:.0%} of its "
          f"parcels in the same-ID 2020 tract), treated as 2010 and allocated: "
          f"**{stats['both_vintages_changed_tract']:,} claims**. This is the main assumption of the crosswalk.", ""]
    L += md(stats["routes"], index=False)
    L += [f"Residential-occupancy claims (codes {RESIDENTIAL_OCCUPANCY}): {cl[cl.is_res].w.sum():,.1f} "
          f"of {cl.w.sum():,.1f} assigned.", "",
          "## Tract metrics (2020 tracts with residential parcels: "
          f"{len(has):,} of {len(tm):,})", ""] + md(desc)
    L += ["Claims density quartile cut-points (claims_all_per1k): " +
          ", ".join(f"Q{i}: {v:,.1f}" for i, v in zip((1, 2, 3), has.claims_all_per1k.quantile([.25, .5, .75]))), "",
          "## NRI flood ratings (tracts)", "", f"Tracts without an NRI row: {missing_nri}.", ""] + md(rate_ct)
    L += ["## Parcels", "",
          f"Residential parcels: {len(pr):,}; without a 2020 tract: {no_tract:,}. Each parcel carries its tract's "
          "claims metrics and NRI ratings (data/processed/parcels_risk.parquet).", ""]
    (NOTES / "phase4_join_risk.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    say("wrote outputs/notes/phase4_join_risk.md")


if __name__ == "__main__":
    main()
