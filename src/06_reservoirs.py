"""Copernicus check: do the parcels inside the EMSR229 radar flood extent lie in the Addicks and Barker reservoir pools?

The Harvey validation (src/06_validation_harvey.py) found that most residential parcels inside the Copernicus radar
extent of 28 August 2017 were improved after 2017 and sit in a few tracts in far west Harris County, where the
Addicks and Barker flood-control reservoirs impounded water during Harvey. This script tests that directly.

Inputs (python src/01_download.py --only reservoirs):
  data/raw/reservoirs/addicks_barker_government_owned_land.geojson  HCFCD: government-owned land of both reservoirs
  data/raw/reservoirs/usace_{addicks,barker}_watershed.geojson      USACE: reservoir watersheds (upstream of the dams)
  data/raw/reservoirs/usgs_*_pool_2017.rdb                          USGS gauges 08073000 / 08072500: reservoir
                                                                    water-surface elevation (ft above NAVD88)
  data/raw/dem/USGS_1_*.tif                                         USGS 3DEP 1 arc-second DEM (m, NAVD88)
  data/raw/harvey_extent/EMSR229_..._vector.zip                     Copernicus radar flood extent
  data/interim/parcel_points.parquet, data/processed/parcels_risk.parquet

Harvey pool: DEM cells at or below the gauge's Harvey peak, inside the reservoir's watershed and connected
(8-neighbour) to its government-owned land. This is a level-pool ("bathtub") approximation at 1 arc-second (~30 m);
it ignores the dam outlets and any water-surface slope, so the pool edge is approximate.

Outputs:
  outputs/reservoirs_summary.json          counts and shares
  outputs/tables/reservoirs.csv            parcels inside the radar extent, by tract (top tracts) and location
  outputs/figures/figS3_reservoirs.png     small map: radar extent, pools, government-owned land, parcels
"""
from __future__ import annotations

import json

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from rasterio.features import rasterize, shapes
from rasterio.merge import merge
from scipy import ndimage

from common import INTERIM, PROCESSED, ROOT, TABLES, git_commit

RAW = ROOT / "data" / "raw"
RES = RAW / "reservoirs"
FIGS = ROOT / "outputs" / "figures"
EMS_ZIP = RAW / "harvey_extent" / "EMSR229_01HOUSTON_01DELINEATION_MAP_v2_vector.zip"
EMS_PREFIX = "VECTOR/EMSR229_01HOUSTON_01DELINEATION_v2_440000_"
FT = 0.3048
GAUGES = {"Addicks Reservoir": ("usgs_08073000_addicks_pool_2017.rdb", "usace_addicks_watershed.geojson"),
          "Barker Reservoir": ("usgs_08072500_barker_pool_2017.rdb", "usace_barker_watershed.geojson")}
WINDOW = (-95.95, 29.62, -95.45, 30.00)  # lon/lat box around both reservoirs and their watersheds
NEAR_M = 500


def gauge_peak(name: str) -> dict:
    d = pd.read_csv(RES / name, sep="\t", comment="#", dtype=str).iloc[1:]  # second row holds field widths
    col = next(c for c in d.columns if c.endswith("_62615"))
    v = pd.to_numeric(d[col], errors="coerce")
    i = v.idxmax()
    return {"peak_ft_navd88": float(v[i]), "time": f"{d.loc[i, 'datetime']} {d.loc[i, 'tz_cd']}",
            "status": d.loc[i, col + "_cd"]}


def harvey_pools(gol: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict]:
    tiles = [rasterio.open(p) for p in sorted((RAW / "dem").glob("USGS_1_*.tif"))]
    dem, tf = merge(tiles, bounds=WINDOW)
    dem = dem[0].astype("float64")
    crs = tiles[0].crs
    nod = tiles[0].nodata
    if nod is not None:
        dem[dem == nod] = np.nan
    pools, info = [], {}
    for name, (rdb, ws_file) in GAUGES.items():
        peak = gauge_peak(rdb)
        level_m = peak["peak_ft_navd88"] * FT
        ws = gpd.read_file(RES / ws_file).to_crs(crs)
        own = gol[gol.NAME == name].to_crs(crs)
        in_ws = rasterize(ws.geometry, out_shape=dem.shape, transform=tf, fill=0, default_value=1).astype(bool)
        in_own = rasterize(own.geometry, out_shape=dem.shape, transform=tf, fill=0, default_value=1).astype(bool)
        wet = (dem <= level_m) & in_ws
        lab, _ = ndimage.label(wet, structure=np.ones((3, 3)))
        keep = np.unique(lab[in_own & wet])
        pool = np.isin(lab, keep[keep > 0])
        geoms = [shapely.geometry.shape(g) for g, v in shapes(pool.astype("uint8"), mask=pool, transform=tf) if v == 1]
        poly = shapely.union_all(geoms)
        pools.append({"name": name, "geometry": poly})
        info[name] = {**peak, "level_m_navd88": round(level_m, 3)}
    return gpd.GeoDataFrame(pools, crs=crs), info


def _where(xs: np.ndarray, ys: np.ndarray, crs, gol_geom) -> dict:
    c = gpd.GeoSeries([shapely.Point(xs.mean(), ys.mean())], crs=crs).to_crs(4326).iloc[0]
    d = shapely.distance(gol_geom, shapely.points(np.c_[xs, ys]))
    return {"centroid_lon": round(c.x, 3), "centroid_lat": round(c.y, 3),
            "min_km_to_government_owned_land": round(float(d.min()) / 1000, 1)}


def main() -> None:
    pts = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "yr_impr", "geometry"])
    pr = pd.read_parquet(PROCESSED / "parcels_risk.parquet", columns=["LOWPARCELID", "GEOID", "class_point"])
    assert (pts.LOWPARCELID.values == pr.LOWPARCELID.values).all(), "parcel order mismatch"
    crs = pts.crs
    src = f"/vsizip/{EMS_ZIP.as_posix()}/{EMS_PREFIX}"
    flood = pyogrio.read_dataframe(src + "crisis_information_poly.shp").to_crs(crs)
    gen = pyogrio.read_dataframe(src + "general_information_poly.shp").to_crs(crs)
    x, y = pts.geometry.x.to_numpy(), pts.geometry.y.to_numpy()
    covered = ~shapely.contains_xy(gen[gen.reliabilit == "Missing data"].union_all(), x, y)
    inside = shapely.contains_xy(flood.union_all(), x, y) & covered  # same definition as the validation
    after = (pts.yr_impr.fillna(9999) > 2017).to_numpy()

    gol = gpd.read_file(RES / "addicks_barker_government_owned_land.geojson")
    pools, pool_info = harvey_pools(gol)
    gol_m, pools_m = gol.to_crs(crs), pools.to_crs(crs)
    in_gol = shapely.contains_xy(gol_m.union_all(), x, y)
    in_pool = shapely.contains_xy(pools_m.union_all(), x, y)
    near_pool = shapely.contains_xy(pools_m.union_all().buffer(NEAR_M), x, y)

    # tracts holding 90% of the parcels inside the radar extent (as in the validation)
    by_t = pd.Series(inside, index=pr.GEOID.values).groupby(level=0).sum().sort_values(ascending=False)
    by_t = by_t[by_t > 0]
    k90 = int((by_t.cumsum() / by_t.sum() < 0.9).sum() + 1)
    top = list(by_t.index[:k90])
    rows = []
    for g in top + ["other tracts"]:
        m = inside & (np.isin(pr.GEOID.values, top, invert=True) if g == "other tracts" else (pr.GEOID.values == g))
        rows.append({"tract": g, "parcels_in_radar_extent": int(m.sum()),
                     "improved_after_2017": int((m & after).sum()),
                     "in_harvey_pool": int((m & in_pool).sum()), f"within_{NEAR_M}m_of_pool": int((m & near_pool).sum()),
                     "in_government_owned_land": int((m & in_gol).sum()),
                     # where the parcels are: centroid (WGS84) and nearest distance to the reservoirs' government land
                     **_where(x[m], y[m], crs, gol_m.union_all())})
    tab = pd.DataFrame(rows)
    tab.to_csv(TABLES / "reservoirs.csv", index=False)

    n = int(inside.sum())
    summ = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "method": "Harvey pool = DEM cells <= gauge peak, inside the reservoir watershed, connected to its "
                  "government-owned land (level-pool approximation, 1 arc-second DEM)",
        "pools": {**pool_info, **{f"{k}_area_km2": round(float(v) / 1e6, 1) for k, v in
                                  zip(pools_m.name, pools_m.area)}},
        "parcels_in_radar_extent": n,
        "pct_in_extent_improved_after_2017": round(100 * float((inside & after).sum()) / n, 1),
        "tracts_holding_90pct": top,
        "parcels_in_extent_in_top_tracts": int(tab.parcels_in_radar_extent[:-1].sum()),
        "parcels_in_extent_in_harvey_pool": int((inside & in_pool).sum()),
        "pct_in_extent_in_harvey_pool": round(100 * float((inside & in_pool).sum()) / n, 1),
        f"pct_in_extent_within_{NEAR_M}m_of_pool": round(100 * float((inside & near_pool).sum()) / n, 1),
        "pct_in_extent_in_government_owned_land": round(100 * float((inside & in_gol).sum()) / n, 1),
        "pct_in_pool_improved_after_2017": round(100 * float((inside & in_pool & after).sum())
                                                 / max(1, int((inside & in_pool).sum())), 1),
        "residential_parcels_in_harvey_pool_all": int(in_pool.sum()),
        "residential_parcels_in_harvey_pool_improved_after_2017": int((in_pool & after).sum()),
        "residential_parcels_in_government_owned_land": int(in_gol.sum()),
    }
    (ROOT / "outputs" / "reservoirs_summary.json").write_text(json.dumps(summ, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summ, indent=1))
    print(tab.to_string(index=False))

    # small map
    fig, ax = plt.subplots(figsize=(6.5, 5.2), dpi=150)
    # frame: both pools plus the radar-extent parcels within 30 km of them (the eastern tract lies outside the frame)
    pb = shapely.box(*pools_m.total_bounds)  # bounding-box arithmetic only: buffering the pixel-edged pools is costly
    near = inside & (shapely.distance(pb, shapely.points(np.c_[x, y])) < 30000)
    xs, ys = np.r_[pb.bounds[0], pb.bounds[2], x[near]], np.r_[pb.bounds[1], pb.bounds[3], y[near]]
    box = shapely.box(xs.min() - 1500, ys.min() - 1500, xs.max() + 1500, ys.max() + 1500)
    gpd.GeoSeries([flood.union_all().intersection(box)], crs=crs).plot(ax=ax, color="#9ecae1", linewidth=0)
    pools_m.boundary.plot(ax=ax, color="#08519c", linewidth=0.8)
    gol_m.boundary.plot(ax=ax, color="#252525", linewidth=0.8, linestyle="--")
    sel = inside & shapely.contains_xy(box, x, y)
    ax.scatter(x[sel & after], y[sel & after], s=1.2, color="#c94a10", label="residential parcel in radar extent, "
               "improved after 2017", rasterized=True)
    ax.scatter(x[sel & ~after], y[sel & ~after], s=1.2, color="#252525", label="… improved by 2017", rasterized=True)
    ax.plot([], [], color="#08519c", label="Harvey pool (DEM at gauge peak)")
    ax.plot([], [], color="#252525", linestyle="--", label="government-owned land (HCFCD)")
    ax.fill([], [], color="#9ecae1", label="Copernicus EMSR229 flood extent")
    ax.set_xlim(box.bounds[0], box.bounds[2]); ax.set_ylim(box.bounds[1], box.bounds[3])
    ax.set_axis_off(); ax.set_aspect("equal")
    leg = ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, fontsize=6, frameon=False)
    ax.set_title("Addicks and Barker reservoirs: radar flood extent and Harvey pools", fontsize=8)
    # source note anchored below the legend (not at a fixed figure position, where it touched the last legend row)
    ax.annotate("One of the five tracts (east Harris County) lies outside this frame. Projection EPSG:3081.\n"
                "Data: Copernicus EMS (© 2017 EU), HCFCD, USACE, USGS 3DEP and gauges 08073000/08072500, HCAD.",
                xy=(0.5, 0), xycoords=leg, xytext=(0, -6), textcoords="offset points",
                ha="center", va="top", fontsize=5, color="#444444")
    fig.savefig(FIGS / "figS3_reservoirs.png", dpi=600, bbox_inches="tight")
    print("wrote outputs/figures/figS3_reservoirs.png")


if __name__ == "__main__":
    main()
