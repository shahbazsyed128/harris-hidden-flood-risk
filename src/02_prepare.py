"""Phase 2 - prepare analysis layers in EPSG:3081 and save GeoParquet to data/interim/.

Outputs (data/interim/):
  harris_county.parquet            county outline (dissolved 2020 tracts)
  tracts2020.parquet               Harris 2020 tracts (GEOID, ALAND, AWATER)
  tracts2010.parquet               Harris 2010 tracts (GEOID10), for the claims crosswalk
  tract_rel_2010_2020.parquet      Census 2010<->2020 tract relationship rows touching Harris
  nfhl_fld_haz_ar.parquet          FEMA flood hazard polygons (FLD_ZONE, ZONE_SUBTY, SFHA_TF)
  nri_harris.parquet               NRI v1.20 tract attributes for Harris (no geometry)
  nfip_harris.parquet              NFIP v3 claims in Harris (selected columns, no geometry)
  parcels_res.parquet              residential parcel polygons, one row per LOWPARCELID
  parcel_points.parquet            one interior point per residential parcel
Report: outputs/notes/phase2_prepare.md and outputs/tables/phase2_counts.csv

Parcel rules (see outputs/notes/phase2_prepare.md for counts):
  * Unit of analysis = parcel polygon group sharing LOWPARCELID (stacked condo units and multi-part
    parcels are merged), so each property footprint is counted once. n_accounts and n_res_accounts
    are kept for a secondary unit-based count.
  * Residential = at least one linked account (LOWPARCELID or HCAD_NUM_1) has an HCAD state_class in
    RESIDENTIAL_CLASSES below.
  * Personal fields (owner, mailing/site address) are never read.
  * Point layer uses shapely point_on_surface ("interior point"), which, unlike the geometric
    centroid, is guaranteed to fall inside the parcel; the true centroid is kept as cx/cy too.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pyogrio
import shapely

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
NOTES = ROOT / "outputs" / "notes"
TABLES = ROOT / "outputs" / "tables"

CRS = "EPSG:3081"  # NAD83 / Texas State Mapping System (meters)
HARRIS = "48201"
RESIDENTIAL_CLASSES = ["A1", "A2", "A4", "B1", "B2", "B3", "B4", "Z1", "Z2", "Z3", "Z4", "Z5"]

counts: list[tuple[str, str, object]] = []  # (section, metric, value)
issues: list[str] = []
t0 = time.time()


def log(section: str, metric: str, value) -> None:
    counts.append((section, metric, value))
    v = f"{value:,}" if isinstance(value, (int, np.integer)) else value
    print(f"[{time.time() - t0:6.0f}s] {section}: {metric} = {v}", flush=True)


def fix_polygons(gs: gpd.GeoSeries, section: str) -> gpd.GeoSeries:
    """Drop Z, repair invalid geometries, keep only polygonal parts."""
    geom = shapely.force_2d(gs.values)
    invalid = ~shapely.is_valid(geom)
    log(section, "invalid geometries before repair", int(invalid.sum()))
    if invalid.any():
        fixed = shapely.make_valid(geom[invalid])
        # make_valid may return GeometryCollections; keep polygonal parts only
        fixed = np.array([_polygonal(g) for g in fixed], dtype=object)
        geom[invalid] = fixed
    # GeometryCollections etc. (e.g. from GDAL's organizePolygons on malformed rings) -> polygonal parts
    nonpoly = ~np.isin(shapely.get_type_id(geom), [3, 6])  # 3 Polygon, 6 MultiPolygon
    log(section, "non-polygon geometries converted to polygonal parts", int(nonpoly.sum()))
    if nonpoly.any():
        geom[nonpoly] = np.array([_polygonal(g) for g in geom[nonpoly]], dtype=object)
    still = ~shapely.is_valid(geom)
    log(section, "invalid geometries after repair", int(still.sum()))
    return gpd.GeoSeries(geom, index=gs.index, crs=gs.crs)


def _polygonal(g):
    if g is None or g.is_empty:
        return g
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    parts = [p for p in shapely.get_parts(g) if p.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def save(gdf: pd.DataFrame, name: str) -> None:
    path = INTERIM / name
    if isinstance(gdf, gpd.GeoDataFrame):
        gdf.to_parquet(path, index=False, compression="zstd", write_covering_bbox=True)
    else:
        gdf.to_parquet(path, index=False, compression="zstd")
    log("output", name, f"{len(gdf):,} rows, {path.stat().st_size / 1e6:.1f} MB")


# ---------------------------------------------------------------------------- census tracts
def prepare_tracts() -> gpd.GeoDataFrame:
    t20 = gpd.read_file(f"/vsizip/{(RAW / 'tiger' / 'tl_2020_48_tract.zip').as_posix()}",
                        # the WHERE column must be among the columns read, otherwise GDAL silently returns 0 rows
                        where="COUNTYFP = '201'", columns=["GEOID", "COUNTYFP", "ALAND", "AWATER"],
                        engine="pyogrio")
    assert len(t20) == 1115, f"expected 1,115 Harris 2020 tracts, got {len(t20)}"
    t20 = t20.drop(columns="COUNTYFP").to_crs(CRS)
    t20["geometry"] = fix_polygons(t20.geometry, "tracts2020")
    log("tracts2020", "Harris 2020 tracts", len(t20))
    save(t20, "tracts2020.parquet")

    county = gpd.GeoDataFrame({"GEOID": [HARRIS]}, geometry=[t20.union_all()], crs=CRS)
    log("county", "area incl. water (km2)", round(county.area.iloc[0] / 1e6, 1))
    save(county, "harris_county.parquet")

    t10 = gpd.read_file(f"/vsizip/{(RAW / 'tiger' / 'tl_2010_48201_tract10.zip').as_posix()}",
                        columns=["GEOID10", "ALAND10", "AWATER10"], engine="pyogrio").to_crs(CRS)
    t10["geometry"] = fix_polygons(t10.geometry, "tracts2010")
    log("tracts2010", "Harris 2010 tracts", len(t10))
    assert len(t10) == 786, f"expected 786 Harris 2010 tracts, got {len(t10)}"
    save(t10, "tracts2010.parquet")

    rel = pd.read_csv(RAW / "tiger" / "tab20_tract20_tract10_natl.txt", sep="|", dtype=str, encoding="utf-8-sig")
    rel = rel[rel.GEOID_TRACT_20.str.startswith(HARRIS) | rel.GEOID_TRACT_10.str.startswith(HARRIS)]
    for c in ["AREALAND_TRACT_20", "AREALAND_TRACT_10", "AREALAND_PART", "AREAWATER_PART"]:
        rel[c] = pd.to_numeric(rel[c])
    rel = rel[["GEOID_TRACT_20", "GEOID_TRACT_10", "AREALAND_TRACT_20", "AREALAND_TRACT_10",
               "AREALAND_PART", "AREAWATER_PART"]]
    log("tract_rel", "relationship rows touching Harris", len(rel))
    save(rel, "tract_rel_2010_2020.parquet")
    return county


# ---------------------------------------------------------------------------- NFHL
def prepare_nfhl(county: gpd.GeoDataFrame) -> None:
    d = RAW / "nfhl"
    official = d / "NFHL_48201C.zip"
    if official.exists():
        uri = f"/vsizip/{official.as_posix()}"
        with zipfile.ZipFile(official) as z:
            shp = next((n for n in z.namelist() if n.upper().endswith("S_FLD_HAZ_AR.SHP")), None)
        if shp:
            gdf = gpd.read_file(f"{uri}/{shp}", engine="pyogrio")
        else:
            gdb = next(n.split(".gdb/")[0] + ".gdb" for n in zipfile.ZipFile(official).namelist() if ".gdb/" in n)
            gdf = gpd.read_file(f"{uri}/{gdb}", layer="S_FLD_HAZ_AR", engine="pyogrio")
        source = "FEMA MSC NFHL_48201C (official)"
    else:
        gdf = gpd.read_file(d / "NFHL_48201C_S_FLD_HAZ_AR_esri.geojson", engine="pyogrio")
        source = "Esri Living Atlas redistribution (DEV FALLBACK - not for publication)"
        issues.append("NFHL is the Esri development fallback, not the official FEMA MSC product. Re-run Phase 2 "
                      "after placing NFHL_48201C.zip in data/raw/nfhl/ (see README).")
    log("nfhl", "source", source)
    gdf = gdf[["FLD_ZONE", "ZONE_SUBTY", "SFHA_TF", "geometry"]].to_crs(CRS)
    log("nfhl", "polygons read", len(gdf))
    gdf["geometry"] = fix_polygons(gdf.geometry, "nfhl")
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notna()]
    for c in ["FLD_ZONE", "ZONE_SUBTY", "SFHA_TF"]:
        gdf[c] = gdf[c].astype("string").str.strip()
    outside = ~gdf.intersects(county.geometry.iloc[0])
    log("nfhl", "polygons not intersecting Harris County", int(outside.sum()))
    save(gdf.reset_index(drop=True), "nfhl_fld_haz_ar.parquet")
    # sidecar read by later phases to label results PROVISIONAL when the dev fallback is in use
    (INTERIM / "nfhl_source.json").write_text(json.dumps(
        {"source": source, "official": official.exists(), "polygons": len(gdf)}, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------- NRI and NFIP
def prepare_nri() -> None:
    cols = ["NRI_VER", "STCOFIPS", "TRACTFIPS", "POPULATION", "BUILDVALUE", "RISK_SCORE", "RISK_RATNG",
            "IFLD_EVNTS", "IFLD_AFREQ", "IFLD_EALB", "IFLD_EALS", "IFLD_EALR", "IFLD_RISKS", "IFLD_RISKR",
            "CFLD_EVNTS", "CFLD_AFREQ", "CFLD_EALB", "CFLD_EALS", "CFLD_EALR", "CFLD_RISKS", "CFLD_RISKR"]
    z = RAW / "nri" / "NRI_Table_CensusTracts_v120.zip"
    with zipfile.ZipFile(z) as zf, zf.open("NRI_Table_CensusTracts.csv") as f:
        parts = [c[c.STCOFIPS == HARRIS] for c in pd.read_csv(f, usecols=cols, dtype=str, chunksize=20_000)]
    nri = pd.concat(parts, ignore_index=True)
    for c in cols:
        if c.endswith(("RISKS", "EALB", "EALS", "AFREQ", "EVNTS")) or c in ("POPULATION", "BUILDVALUE", "RISK_SCORE"):
            nri[c] = pd.to_numeric(nri[c])
    nri["TRACTFIPS"] = nri["TRACTFIPS"].str.zfill(11)
    log("nri", "Harris tracts", len(nri))
    save(nri, "nri_harris.parquet")


def prepare_nfip() -> None:
    cols = ["id", "countyCode", "censusGeoid", "latitude", "longitude", "yearOfLoss", "dateOfLoss",
            "occupancyType", "primaryResidenceIndicator", "ratedFloodZone", "floodZoneCurrent",
            "buildingDamageAmount", "amountPaidOnBuildingClaim", "amountPaidOnContentsClaim",
            "netBuildingPaymentAmount", "causeOfDamage", "floodEvent", "numberOfUnits", "policyCount"]
    f = RAW / "nfip" / "NfipClaimsV3.parquet"
    have = set(pq.ParquetFile(f).schema_arrow.names)
    missing = [c for c in cols if c not in have]
    if missing:
        raise KeyError(f"NFIP fields not found: {missing}")
    df = pq.read_table(f, columns=cols, filters=[("countyCode", "=", HARRIS)]).to_pandas()
    log("nfip", "Harris claims", len(df))
    log("nfip", "claims without censusGeoid", int(df.censusGeoid.isna().sum()))
    save(df, "nfip_harris.parquet")


# ---------------------------------------------------------------------------- parcels
def read_accounts() -> pd.DataFrame:
    z = RAW / "hcad" / "Real_acct_owner_2026.zip"
    keep = []
    with zipfile.ZipFile(z) as zf, zf.open("real_acct.txt") as f:
        for chunk in pd.read_csv(f, sep="\t", dtype=str, chunksize=400_000, encoding="latin-1",
                                 quoting=csv.QUOTE_NONE, usecols=["acct", "state_class", "yr_impr", "bld_ar"]):
            keep.append(chunk.apply(lambda s: s.str.strip()))
    acct = pd.concat(keep, ignore_index=True)
    log("hcad_accounts", "accounts", len(acct))
    bad = ~acct.state_class.fillna("").str.match(r"^[A-Z0-9]{1,4}$") | acct.state_class.str.isdigit().fillna(False)
    if bad.any():
        issues.append(f"{int(bad.sum())} account(s) with an implausible state_class value "
                      f"({', '.join(sorted(acct.loc[bad, 'state_class'].fillna('<null>').unique())[:5])}); "
                      "treated as non-residential.")
    acct["is_res"] = acct.state_class.isin(RESIDENTIAL_CLASSES)
    log("hcad_accounts", "residential accounts", int(acct.is_res.sum()))
    return acct.set_index("acct")


def prepare_parcels(county: gpd.GeoDataFrame) -> None:
    acct = read_accounts()
    uri = f"/vsizip/{(RAW / 'hcad' / 'Parcels_2026_Oct.zip').as_posix()}/Parcels.gdb"
    # use_arrow=False on purpose: the parcel layer contains true curves (circular arcs). pyogrio's
    # standard reader makes GDAL return linear approximations; the Arrow reader passes curves through,
    # which shapely cannot read.
    p = gpd.read_file(uri, layer="Parcels", engine="pyogrio", use_arrow=False,
                      columns=["LOWPARCELID", "HCAD_NUM_1", "Stacked"])
    log("parcels", "polygons read", len(p))
    for c in ["LOWPARCELID", "HCAD_NUM_1"]:
        p[c] = p[c].astype("string").str.strip().replace("", pd.NA)
    p["Stacked"] = pd.to_numeric(p["Stacked"], errors="coerce")

    empty = p.geometry.isna() | p.geometry.is_empty
    log("parcels", "null/empty geometries (dropped)", int(empty.sum()))
    p = p[~empty]
    nolow = p.LOWPARCELID.isna()
    log("parcels", "polygons without LOWPARCELID (dropped)", int(nolow.sum()))
    p = p[~nolow]

    # residential flag via either key
    res_set = set(acct.index[acct.is_res])
    p["res_low"] = p.LOWPARCELID.isin(res_set)
    p["res_num"] = p.HCAD_NUM_1.isin(res_set).fillna(False)
    log("parcels", "HCAD_NUM_1 not found in real_acct", int((p.HCAD_NUM_1.notna() & ~p.HCAD_NUM_1.isin(acct.index)).sum()))
    log("parcels", "LOWPARCELID not found in real_acct", int((~p.LOWPARCELID.isin(acct.index)).sum()))

    # one row per LOWPARCELID: polygon groups
    g = p.groupby("LOWPARCELID", sort=False)
    agg = pd.DataFrame({
        "n_polygons": g.size(),
        "n_accounts": g.HCAD_NUM_1.nunique(),
        "n_res_accounts": p[p.res_num].groupby("LOWPARCELID").HCAD_NUM_1.nunique(),
        "any_res": g.res_low.any() | g.res_num.any(),
        "stacked": g.Stacked.max(),
    })
    agg["n_res_accounts"] = agg["n_res_accounts"].fillna(0).astype("int32")
    agg.loc[agg.n_res_accounts.eq(0) & agg.any_res, "n_res_accounts"] = 1  # LOWPARCELID itself residential
    log("parcels", "unique LOWPARCELID groups", len(agg))
    log("parcels", "groups with >1 polygon", int((agg.n_polygons > 1).sum()))

    res_ids = agg.index[agg.any_res]
    p = p[p.LOWPARCELID.isin(res_ids)]
    log("parcels", "residential polygons (before merge)", len(p))

    # geometry per group: single polygons as-is; multi-polygon groups unioned (stacked copies collapse)
    p = p.to_crs(CRS)
    p["geometry"] = fix_polygons(p.geometry, "parcels")
    multi = p.LOWPARCELID.duplicated(keep=False)
    single = p.loc[~multi, ["LOWPARCELID", "geometry"]]
    merged = p.loc[multi, ["LOWPARCELID", "geometry"]].dissolve(by="LOWPARCELID", as_index=False)
    log("parcels", "multi-polygon groups merged", len(merged))
    res = pd.concat([single, merged], ignore_index=True)
    res = gpd.GeoDataFrame(res, geometry="geometry", crs=CRS)

    # attributes from the LOWPARCELID account (fall back to any residential member account)
    first_res_acct = (p[p.res_num].drop_duplicates("LOWPARCELID").set_index("LOWPARCELID").HCAD_NUM_1)
    attr_acct = res.LOWPARCELID.where(res.LOWPARCELID.isin(res_set), res.LOWPARCELID.map(first_res_acct))
    a = acct.reindex(attr_acct.values)
    res["state_class"] = a.state_class.values
    res["yr_impr"] = pd.to_numeric(pd.Series(a.yr_impr.values, index=res.index), errors="coerce").astype("Int32")
    res = res.join(agg[["n_polygons", "n_accounts", "n_res_accounts", "stacked"]], on="LOWPARCELID")
    res["area_m2"] = res.area.round(1)

    zero = res.area_m2 <= 1
    log("parcels", "residential parcels with area <= 1 m2 (dropped)", int(zero.sum()))
    res = res[~zero]

    # Harris County check via interior point
    pts = res.geometry.representative_point()  # shapely point_on_surface
    inside = pts.within(county.geometry.iloc[0])
    log("parcels", "residential parcels whose interior point is outside Harris County (dropped)", int((~inside).sum()))
    res, pts = res[inside].reset_index(drop=True), pts[inside].reset_index(drop=True)
    log("parcels", "RESIDENTIAL PARCELS (final)", len(res))
    log("parcels", "residential accounts represented", int(res.n_res_accounts.sum()))

    by_class = res.state_class.value_counts().rename_axis("state_class").reset_index(name="parcels")
    by_class.to_csv(TABLES / "phase2_parcels_by_state_class.csv", index=False)

    save(res, "parcels_res.parquet")
    cent = res.geometry.centroid
    points = gpd.GeoDataFrame(
        res.drop(columns="geometry").assign(cx=cent.x.round(2), cy=cent.y.round(2),
                                            centroid_inside=cent.within(res.geometry)),
        geometry=pts, crs=CRS)
    log("parcels", "parcels whose geometric centroid falls outside the parcel", int((~points.centroid_inside).sum()))
    save(points, "parcel_points.parquet")
    return by_class


# ---------------------------------------------------------------------------- report
def write_report(by_class: pd.DataFrame) -> None:
    df = pd.DataFrame(counts, columns=["section", "metric", "value"])
    df.to_csv(TABLES / "phase2_counts.csv", index=False)
    lines = ["# Phase 2 - preparation report", "",
             "Generated by `src/02_prepare.py`. All layers in EPSG:3081 (NAD83 / Texas State Mapping System).", "",
             f"Residential state classes: `{', '.join(RESIDENTIAL_CLASSES)}`.", "",
             "## Counts and checks", "", "| section | metric | value |", "|---|---|---|"]
    for s, m, v in counts:
        lines.append(f"| {s} | {m} | {f'{v:,}' if isinstance(v, (int, np.integer)) else v} |")
    lines += ["", "## Residential parcels by state class (of the attribute account)", "",
              "| state_class | parcels |", "|---|---|"]
    lines += [f"| {r.state_class} | {r.parcels:,} |" for r in by_class.itertuples()]
    lines += ["", "## Data-quality issues", ""] + [f"- {i}" for i in issues]
    (NOTES / "phase2_prepare.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote outputs/notes/phase2_prepare.md ({time.time() - t0:.0f}s)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["nfhl"],
                    help="rebuild only this layer (e.g. after adding the official NFHL); no report rewrite")
    args = ap.parse_args()
    for d in (INTERIM, NOTES, TABLES):
        d.mkdir(parents=True, exist_ok=True)
    if args.only == "nfhl":
        prepare_nfhl(gpd.read_parquet(INTERIM / "harris_county.parquet"))
        return
    county = prepare_tracts()
    prepare_nfhl(county)
    prepare_nri()
    prepare_nfip()
    by_class = prepare_parcels(county)
    write_report(by_class)


if __name__ == "__main__":
    main()
