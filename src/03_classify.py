"""Phase 3 - classify residential parcels by FEMA flood zone (NFHL S_FLD_HAZ_AR).

Classes
  SFHA_100YR  FLD_ZONE in {A, AE, AH, AO, AR, A99, V, VE}
  ZONE_500YR  FLD_ZONE == X and ZONE_SUBTY is a "0.2 PCT / 0.2 Percent annual chance" subtype
  MINIMAL     any other zone (e.g. X levee-protected, X minimal) or no mapped hazard

Methods
  1. point (primary): class of the hazard polygon containing the parcel's interior point
     (data/interim/parcel_points.parquet). Overlaps resolved SFHA_100YR > ZONE_500YR > MINIMAL.
  2. overlap (check): share of parcel area in SFHA_100YR (sfha_share) and in ZONE_500YR (z500_share).
     At threshold X: SFHA_100YR if sfha_share >= X, else ZONE_500YR if sfha_share + z500_share >= X,
     else MINIMAL. Primary check X = OVERLAP_X; the shares are saved so Phase 6 can vary X.

Speed/memory: hazard polygons are cut into GRID_M x GRID_M tiles, then parcel/tile pairs from an
STRtree are intersected in vectorized chunks (fully-contained parcels skip the intersection).

Outputs
  data/processed/parcel_fema.parquet          per parcel: classes, zone detail, shares (no geometry)
  outputs/tables/phase3_class_counts.csv      parcels and residential accounts per class and method
  outputs/tables/phase3_point_vs_overlap.csv  cross-tabulation of the two methods
  outputs/tables/phase3_zone_detail.csv       parcels by FLD_ZONE / ZONE_SUBTY (point method)
  outputs/tables/phase3_overlap_thresholds.csv  class counts for several X values
  outputs/notes/phase3_classify.md
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "outputs" / "tables"
NOTES = ROOT / "outputs" / "notes"

SFHA_ZONES = {"A", "AE", "AH", "AO", "AR", "A99", "V", "VE"}
CLASSES = ["SFHA_100YR", "ZONE_500YR", "MINIMAL"]
RANK = {c: i for i, c in enumerate(CLASSES)}  # lower rank wins
OVERLAP_X = 0.50
THRESHOLDS = [0.01, 0.10, 0.25, 0.50, 0.75]
GRID_M = 500.0
CHUNK = 400_000
t0 = time.time()


def say(msg: str) -> None:
    print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)


def hazard_class(zone: pd.Series, subty: pd.Series) -> pd.Series:
    z = zone.fillna("").str.strip().str.upper()
    s = subty.fillna("").str.strip().str.upper()
    is_500 = (z == "X") & (s.str.startswith("0.2 PCT") | s.str.startswith("0.2 PERCENT"))
    return pd.Series(np.select([z.isin(SFHA_ZONES), is_500], ["SFHA_100YR", "ZONE_500YR"], "MINIMAL"),
                     index=zone.index)


def tile_hazard(haz: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Cut hazard polygons into grid tiles (keeps parent attributes)."""
    xmin, ymin, xmax, ymax = haz.total_bounds
    xs = np.arange(np.floor(xmin / GRID_M) * GRID_M, xmax + GRID_M, GRID_M)
    ys = np.arange(np.floor(ymin / GRID_M) * GRID_M, ymax + GRID_M, GRID_M)
    gx, gy = np.meshgrid(xs[:-1], ys[:-1])
    cells = shapely.box(gx.ravel(), gy.ravel(), gx.ravel() + GRID_M, gy.ravel() + GRID_M)
    tree = shapely.STRtree(cells)
    hidx, cidx = tree.query(haz.geometry.values, predicate="intersects")
    hgeom = haz.geometry.values[hidx]
    shapely.prepare(hgeom)
    inside = shapely.contains(hgeom, cells[cidx])
    pieces = np.where(inside, cells[cidx], None)
    todo = ~inside
    pieces[todo] = shapely.intersection(hgeom[todo], cells[cidx][todo])
    pieces = shapely.make_valid(pieces)
    out = haz.iloc[hidx].drop(columns="geometry").reset_index(drop=True)
    out = gpd.GeoDataFrame(out, geometry=pieces, crs=haz.crs).explode(index_parts=False)
    out = out[out.geom_type.isin(["Polygon", "MultiPolygon"]) & ~out.is_empty & (out.area > 0)]
    return out.reset_index(drop=True)


def point_method(points: gpd.GeoDataFrame, pieces: gpd.GeoDataFrame) -> pd.DataFrame:
    tree = shapely.STRtree(pieces.geometry.values)
    pi, hi = tree.query(points.geometry.values, predicate="intersects")
    hits = pd.DataFrame({"i": pi, "cls": pieces["cls"].values[hi], "FLD_ZONE": pieces["FLD_ZONE"].values[hi],
                         "ZONE_SUBTY": pieces["ZONE_SUBTY"].values[hi]})
    hits["rank"] = hits.cls.map(RANK)
    n_multi = int((hits.groupby("i").cls.nunique() > 1).sum())
    say(f"point method: {len(hits):,} point-tile hits; points touching >1 class: {n_multi:,}")
    best = hits.sort_values(["i", "rank", "FLD_ZONE"]).drop_duplicates("i").set_index("i")
    res = pd.DataFrame(index=np.arange(len(points)))
    res["class_point"] = best.cls.reindex(res.index).fillna("MINIMAL")
    res["zone_point"] = best.FLD_ZONE.reindex(res.index).fillna("<no mapped hazard>")
    res["subty_point"] = best.ZONE_SUBTY.reindex(res.index)
    return res, n_multi


def overlap_shares(parcels: gpd.GeoDataFrame, pieces: gpd.GeoDataFrame) -> pd.DataFrame:
    pieces = pieces[pieces.cls.isin(["SFHA_100YR", "ZONE_500YR"])].reset_index(drop=True)
    pgeom = pieces.geometry.values
    tree = shapely.STRtree(pgeom)
    geom = parcels.geometry.values
    area = shapely.area(geom)
    acc = {"SFHA_100YR": np.zeros(len(geom)), "ZONE_500YR": np.zeros(len(geom))}
    for start in range(0, len(geom), CHUNK):
        sl = slice(start, min(start + CHUNK, len(geom)))
        ai, bi = tree.query(geom[sl], predicate="intersects")
        ai = ai + start
        a, b = geom[ai], pgeom[bi]
        shapely.prepare(b)
        full = shapely.contains(b, a)
        inter = np.where(full, area[ai], 0.0)
        part = ~full
        inter[part] = shapely.area(shapely.intersection(a[part], b[part]))
        cls = pieces.cls.values[bi]
        for c in acc:
            m = cls == c
            np.add.at(acc[c], ai[m], inter[m])
        say(f"overlap: parcels {sl.stop:,}/{len(geom):,}; pairs {len(ai):,} ({int(full.sum()):,} fully inside)")
    return pd.DataFrame({"sfha_share": np.clip(acc["SFHA_100YR"] / area, 0, 1),
                         "z500_share": np.clip(acc["ZONE_500YR"] / area, 0, 1)})


def overlap_class(sfha: pd.Series, z500: pd.Series, x: float) -> pd.Series:
    return pd.Series(np.select([sfha >= x, (sfha + z500) >= x], ["SFHA_100YR", "ZONE_500YR"], "MINIMAL"),
                     index=sfha.index)


def counts(df: pd.DataFrame, col: str, method: str) -> pd.DataFrame:
    g = df.groupby(col).agg(parcels=("LOWPARCELID", "size"), res_accounts=("n_res_accounts", "sum"))
    g = g.reindex(CLASSES).fillna(0).astype(int)
    g["pct_parcels"] = (100 * g.parcels / g.parcels.sum()).round(2)
    g["pct_res_accounts"] = (100 * g.res_accounts / g.res_accounts.sum()).round(2)
    return g.rename_axis("class").reset_index().assign(method=method)


def md_table(df: pd.DataFrame) -> list[str]:
    out = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join(f"{v:,}" if isinstance(v, (int, np.integer)) else str(v) for v in r) + " |")
    return out + [""]


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    provisional = not src["official"]

    haz = gpd.read_parquet(INTERIM / "nfhl_fld_haz_ar.parquet")
    haz["cls"] = hazard_class(haz.FLD_ZONE, haz.ZONE_SUBTY)
    say(f"hazard polygons by class: {haz.cls.value_counts().to_dict()}")
    sf = haz[haz.cls == "SFHA_100YR"].geometry.union_all()
    z5 = haz[haz.cls == "ZONE_500YR"].geometry.union_all()
    overlap_km2 = sf.intersection(z5).area / 1e6
    # within-class overlap = summed polygon area - dissolved area (0 means shares cannot double count)
    within = {c: (haz[haz.cls == c].area.sum() - u.area) / 1e6 for c, u in (("SFHA_100YR", sf), ("ZONE_500YR", z5))}
    say(f"SFHA/500-yr polygon overlap: {overlap_km2:.4f} km2; within-class overlap km2: "
        f"{ {k: round(v, 4) for k, v in within.items()} }")
    pieces = tile_hazard(haz)
    say(f"hazard tiles: {len(pieces):,}")

    points = gpd.read_parquet(INTERIM / "parcel_points.parquet",
                              columns=["LOWPARCELID", "n_res_accounts", "state_class", "geometry"])
    parcels = gpd.read_parquet(INTERIM / "parcels_res.parquet", columns=["LOWPARCELID", "geometry"])
    assert (points.LOWPARCELID.values == parcels.LOWPARCELID.values).all(), "parcel/point order mismatch"
    say(f"parcels: {len(parcels):,}")

    pt, n_multi = point_method(points, pieces)
    sh = overlap_shares(parcels, pieces)
    out = pd.concat([points.drop(columns="geometry").reset_index(drop=True), pt, sh], axis=1)
    out["class_overlap50"] = overlap_class(out.sfha_share, out.z500_share, OVERLAP_X)
    out.to_parquet(PROCESSED / "parcel_fema.parquet", index=False, compression="zstd")
    say(f"wrote data/processed/parcel_fema.parquet ({len(out):,} rows)")

    # ---- tables
    c = pd.concat([counts(out, "class_point", "interior point"),
                   counts(out, "class_overlap50", f"area overlap >= {OVERLAP_X:.0%}")])
    c = c[["method", "class", "parcels", "pct_parcels", "res_accounts", "pct_res_accounts"]]
    c.to_csv(TABLES / "phase3_class_counts.csv", index=False)

    xt = pd.crosstab(out.class_point, out.class_overlap50).reindex(index=CLASSES, columns=CLASSES, fill_value=0)
    xt.index.name, xt.columns.name = "point \\ overlap50", None
    xt.to_csv(TABLES / "phase3_point_vs_overlap.csv")
    agree = np.trace(xt.values) / xt.values.sum()

    zd = (out.assign(ZONE_SUBTY=out.subty_point.fillna(""))
          .groupby(["class_point", "zone_point", "ZONE_SUBTY"]).size().rename("parcels").reset_index()
          .sort_values("parcels", ascending=False))
    zd.to_csv(TABLES / "phase3_zone_detail.csv", index=False)

    th = []
    for x in THRESHOLDS:
        vc = overlap_class(out.sfha_share, out.z500_share, x).value_counts().reindex(CLASSES, fill_value=0)
        th.append({"threshold": x, **{k: int(v) for k, v in vc.items()}})
    th = pd.DataFrame(th)
    th.to_csv(TABLES / "phase3_overlap_thresholds.csv", index=False)

    partial = int(((out.sfha_share > 0) & (out.sfha_share < 1)).sum())
    any_sfha = int((out.sfha_share > 0).sum())

    # ---- note
    L = ["# Phase 3 - FEMA flood-zone classification of residential parcels", ""]
    if provisional:
        L += ["> **PROVISIONAL.** Flood zones come from the development fallback "
              f"({src['source']}). Re-run Phases 2 (`--only nfhl`) and 3 with the official FEMA NFHL "
              "before using these numbers.", ""]
    L += [f"NFHL source: {src['source']} ({src['polygons']:,} polygons). Parcels: {len(out):,} residential "
          f"(Phase 2). Hazard polygons were cut into {GRID_M:.0f} m tiles ({len(pieces):,} tiles).", "",
          "## Class rules", "",
          f"- SFHA_100YR: FLD_ZONE in {sorted(SFHA_ZONES)}",
          "- ZONE_500YR: FLD_ZONE = X and ZONE_SUBTY starting with '0.2 PCT' or '0.2 PERCENT' (case-insensitive)",
          "- MINIMAL: all other zones, or no mapped hazard", "",
          f"Hazard polygons by class: {haz.cls.value_counts().to_dict()}. "
          f"Overlap between SFHA and 500-year polygons: {overlap_km2:.4f} km2. Overlap among polygons of the "
          f"same class (summed area minus dissolved area): SFHA {within['SFHA_100YR']:.4f} km2, "
          f"500-year {within['ZONE_500YR']:.4f} km2. Area shares are capped at 1.", "",
          "## Parcels per class", ""] + md_table(c)
    L += ["## Interior-point vs area-overlap (>= 50%) method", "",
          f"Agreement: **{agree:.2%}** of parcels get the same class. "
          f"Parcels touching the SFHA at all: {any_sfha:,}; partly inside the SFHA (0 < share < 1): {partial:,}. "
          f"Interior points touching more than one class (on a boundary): {n_multi:,}.", ""] + md_table(xt.reset_index())
    L += ["## Area-overlap classes at other thresholds", ""] + md_table(th)
    L += ["## Parcels by mapped zone (interior-point method)", ""] + md_table(zd)
    (NOTES / "phase3_classify.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    say("wrote outputs/notes/phase3_classify.md")
    print(c.to_string(index=False))
    print(xt)


if __name__ == "__main__":
    main()
