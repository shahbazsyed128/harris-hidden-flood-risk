"""Phase 9 (optional) - an explainable, tract-level estimate of flood-claims likelihood.

Question: can public physical predictors (terrain, streams, impervious cover) plus the FEMA map, with or
without the FEMA National Risk Index, tell which census tracts have a high NFIP claims history?

Unit      2020 census tracts with >= 50 residential parcels (the same tracts that can fire the claims
          trigger of the hidden-risk rule, src/common.py).
Target    1 if NFIP claims per 1,000 residential parcels >= the rule's P75 threshold, else 0.
Models    random forest (explainable through permutation importance) and a logistic-regression baseline.
          Feature set A: terrain + streams + impervious + FEMA-map shares.   Set B: A + NRI flood scores.
Validation  spatial cross-validation: tract centroids are grouped into 10 k-means clusters, and whole
          clusters are held out (5 folds), repeated with 5 seeds. Random stratified 5-fold CV is reported
          only to show how much optimism spatial leakage adds. AUC is computed on held-out folds only;
          permutation importance is computed on held-out folds only.
Map layer the out-of-fold random-forest probability of set A (no NRI, so the layer adds information the
          hidden-risk rule does not already use). It is an ESTIMATE, not an official determination.

Inputs (python src/01_download.py --only dem nhd nlcd):
  data/raw/dem/USGS_1_*_20260623.tif     USGS 3DEP 1 arc-second DEM (4 tiles)
  data/raw/nhd/NHD_H_1204_HU4_GDB.zip    USGS NHD, HU4 1204 (covers 99.9999% of Harris County)
  data/raw/nlcd/NLCD_2021_Impervious_Harris.tif   NLCD 2021 percent impervious (MRLC WCS cut)
  data/processed/tracts_risk.parquet     Phase 4 tract table
Outputs:
  data/processed/ml_tracts.parquet       tract features, target and model estimates
  data/derived/ml_estimate.csv           GEOID, ml_estimate, ml_in_cv: committed, read by 08_export.py for the
                                         web map's "Model estimate" layer (CI does not re-run this script)
  outputs/tables/phase9_features.csv     tract features (GEOID + predictors + target)
  outputs/tables/phase9_auc_folds.csv    AUC for every model x feature set x CV scheme x repeat x fold
  outputs/tables/phase9_auc.csv          AUC summary (mean, SD, min, max over folds)
  outputs/tables/phase9_importance.csv   held-out permutation importance (RF, spatial CV)
  outputs/tables/phase9_logit_coef.csv   standardized logistic-regression coefficients (full fit)
  outputs/figures/phase9_ml_importance.{png,svg}, phase9_ml_estimate_map.{png,svg}
  outputs/notes/phase9_ml.md
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyogrio  # noqa: E402
import rasterio  # noqa: E402
from rasterio.features import rasterize  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from rasterio.warp import Resampling, reproject  # noqa: E402
from scipy import ndimage  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import brier_score_loss, roc_auc_score  # noqa: E402
from sklearn.model_selection import GroupKFold, StratifiedKFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from common import NOTES, PROCESSED, ROOT, TABLES, HiddenRiskRule, claims_threshold, md_table  # noqa: E402

RAW = ROOT / "data" / "raw"
# permutation_importance with a parallel forest triggers a harmless scikit-learn notice per call
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")
FIG = ROOT / "outputs" / "figures"
CRS = "EPSG:3081"
CELL = 30.0                 # analysis grid (m); the DEM is 1 arc-second (~30 m), NLCD is 30 m
PAD = 3000.0                # grid extends 3 km past the county so streams just outside count
# NHD FType codes kept as the drainage network: 460 StreamRiver, 558 ArtificialPath (centerlines through
# water bodies), 336 CanalDitch (Houston's engineered drainage), 468 Drainageway, 334 Connector.
# Dropped: 566 Coastline, 428 Pipeline.
STREAM_FTYPES = (460, 558, 336, 468, 334)
LOW_REL_M = 2.0             # "low-lying": less than 2 m above the nearest mapped stream cell
N_CLUSTERS, N_FOLDS, N_REPEATS = 10, 5, 5
PERM_REPEATS = 10

PHYS = ["elev_mean", "slope_mean", "rel_elev_mean", "low_share", "dist_stream_mean", "stream_density",
        "imperv_mean"]
FEMA = ["sfha_share", "z500_share"]
NRI = ["nri_inland", "nri_coastal"]
# P: physical only (does public terrain/stream/land-cover data carry signal without the FEMA map?)
FEATURE_SETS = {"P": PHYS, "A": PHYS + FEMA, "B": PHYS + FEMA + NRI}
LABELS = {
    "elev_mean": "Mean elevation (m)",
    "slope_mean": "Mean slope (degrees)",
    "rel_elev_mean": "Mean height above nearest stream (m)",
    "low_share": f"Share of land < {LOW_REL_M:g} m above nearest stream",
    "dist_stream_mean": "Mean distance to nearest stream (m)",
    "stream_density": "Stream and ditch density (km/km²)",
    "imperv_mean": "Mean impervious surface (%)",
    "sfha_share": "Share of parcels in the FEMA 100-year zone",
    "z500_share": "Share of parcels in the FEMA 500-year zone",
    "nri_inland": "NRI inland flood risk score",
    "nri_coastal": "NRI coastal flood risk score",
}
MAP_SET = "A"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, AXIS = "#191919", "#666666", "#c2c2c2"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS, "svg.fonttype": "none",
    "savefig.dpi": 600, "figure.dpi": 100,
})


# ---------------------------------------------------------------------------- inputs
def require(path: Path) -> Path:
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}: run  python src/01_download.py --only dem nhd nlcd")
    return path


def nhd_path() -> str:
    z = require(RAW / "nhd" / "NHD_H_1204_HU4_GDB.zip")
    return f"/vsizip/{z.as_posix()}/NHD_H_1204_HU4_GDB.gdb"


def grid_for(tracts: gpd.GeoDataFrame) -> tuple[rasterio.Affine, tuple[int, int]]:
    x0, y0, x1, y1 = tracts.total_bounds
    x0, y0 = np.floor((x0 - PAD) / CELL) * CELL, np.floor((y0 - PAD) / CELL) * CELL
    x1, y1 = np.ceil((x1 + PAD) / CELL) * CELL, np.ceil((y1 + PAD) / CELL) * CELL
    shape = (int(round((y1 - y0) / CELL)), int(round((x1 - x0) / CELL)))
    return from_origin(x0, y1, CELL, CELL), shape


def warp_to_grid(paths: list[Path], transform, shape, resampling, src_nodata="file") -> np.ndarray:
    """Mosaic + reproject rasters onto the analysis grid (float32, NaN where no data).

    src_nodata="file" uses the nodata value stored in the file; pass a number to override it.
    """
    out = np.full(shape, np.nan, dtype="float32")
    for p in paths:
        with rasterio.open(p) as src:
            tmp = np.full(shape, np.nan, dtype="float32")
            reproject(rasterio.band(src, 1), tmp, src_nodata=src.nodata if src_nodata == "file" else src_nodata, dst_nodata=np.nan,
                      dst_transform=transform, dst_crs=CRS, resampling=resampling)
        out = np.where(np.isnan(out), tmp, out)
    return out


def load_streams(tracts: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    bbox = tuple(tracts.to_crs(4269).total_bounds + np.array([-0.05, -0.05, 0.05, 0.05]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # measured (M) geometries are read as Z
        fl = pyogrio.read_dataframe(nhd_path(), layer="NHDFlowline", columns=["ftype"], bbox=bbox)
    fl = fl[fl.ftype.isin(STREAM_FTYPES)].copy()
    fl["geometry"] = fl.geometry.force_2d()
    return fl.to_crs(CRS)


def hu4_coverage(tracts: gpd.GeoDataFrame) -> float:
    w = gpd.read_file(nhd_path(), layer="WBDHU4").to_crs(CRS)
    county = tracts.union_all()
    return float(county.intersection(w.union_all()).area / county.area)


# ---------------------------------------------------------------------------- features
def build_features(tracts: gpd.GeoDataFrame) -> tuple[pd.DataFrame, dict]:
    transform, shape = grid_for(tracts)
    print(f"grid {shape[1]} x {shape[0]} cells of {CELL:g} m ({shape[0] * shape[1] / 1e6:.1f} M)", flush=True)

    dem_files = sorted((RAW / "dem").glob("USGS_1_*_20260623.tif"))
    if len(dem_files) != 4:
        sys.exit("expected 4 DEM tiles in data/raw/dem: run  python src/01_download.py --only dem")
    dem = warp_to_grid(dem_files, transform, shape, Resampling.bilinear)
    imp = warp_to_grid([require(RAW / "nlcd" / "NLCD_2021_Impervious_Harris.tif")], transform, shape,
                       Resampling.nearest, src_nodata=255)
    # Same 30 m cell size, so nearest keeps the published values. The WCS cut flags 0 as nodata, but in
    # this product 0 means "0% impervious" (the window has no fill: every cell is 0-100), so the flag is
    # overridden with 255, a value the product does not use.
    imp[(imp < 0) | (imp > 100)] = np.nan
    print("rasters warped", flush=True)

    streams = load_streams(tracts)
    smask = rasterize(((g, 1) for g in streams.geometry), out_shape=shape, transform=transform,
                      fill=0, all_touched=True, dtype="uint8").astype(bool)
    smask &= ~np.isnan(dem)
    # Euclidean distance to, and DEM value of, the nearest stream cell. This "height above nearest stream"
    # is a simple terrain proxy, not a hydrologically conditioned HAND (no flow routing).
    dist, (iy, ix) = ndimage.distance_transform_edt(~smask, sampling=CELL, return_indices=True)
    rel = dem - dem[iy, ix]
    del iy, ix
    gy, gx = np.gradient(np.where(np.isnan(dem), np.nanmean(dem), dem), CELL)
    slope = np.degrees(np.arctan(np.hypot(gx, gy))).astype("float32")
    slope[np.isnan(dem)] = np.nan
    del gx, gy
    print(f"streams: {len(streams):,} NHD flowlines, {smask.mean():.2%} of grid cells", flush=True)

    ids = rasterize(((g, i + 1) for i, g in enumerate(tracts.geometry)), out_shape=shape,
                    transform=transform, fill=0, dtype="int32")
    n = len(tracts) + 1

    def tract_mean(a: np.ndarray) -> np.ndarray:
        ok = (ids > 0) & ~np.isnan(a)
        s = np.bincount(ids[ok], weights=a[ok].astype("float64"), minlength=n)
        c = np.bincount(ids[ok], minlength=n)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (s / c)[1:]

    cells = np.bincount(ids.ravel(), minlength=n)[1:]
    f = pd.DataFrame({"GEOID": tracts.GEOID.values, "grid_cells": cells})
    f["elev_mean"] = tract_mean(dem)
    f["slope_mean"] = tract_mean(slope)
    f["rel_elev_mean"] = tract_mean(rel)
    f["low_share"] = tract_mean(np.where(np.isnan(rel), np.nan, (rel < LOW_REL_M).astype("float32")))
    f["dist_stream_mean"] = tract_mean(dist.astype("float32"))
    f["imperv_mean"] = tract_mean(imp)

    seg = gpd.overlay(streams[["geometry"]], tracts[["GEOID", "geometry"]], how="intersection",
                      keep_geom_type=True)
    km = seg.assign(km=seg.length / 1000).groupby("GEOID").km.sum()
    area_km2 = pd.Series(tracts.area.values / 1e6, index=tracts.GEOID)
    f["stream_density"] = (km.reindex(area_km2.index).fillna(0) / area_km2).values

    t = tracts.set_index("GEOID").loc[f.GEOID]
    with np.errstate(invalid="ignore", divide="ignore"):
        f["sfha_share"] = (t.sfha_parcels / t.res_parcels).astype("float64").values
        f["z500_share"] = (t.z500_parcels / t.res_parcels).astype("float64").values
    f["nri_inland"] = t.IFLD_RISKS.values
    f["nri_coastal"] = t.CFLD_RISKS.fillna(0).values  # NRI leaves coastal flood blank for inland tracts

    info = {"grid_cols": shape[1], "grid_rows": shape[0], "cell_m": CELL,
            "nhd_flowlines": int(len(streams)), "stream_cells_share": float(smask.mean()),
            "dem_cells_missing_in_county": float(np.isnan(dem[ids > 0]).mean()),
            "imperv_cells_missing_in_county": float(np.isnan(imp[ids > 0]).mean())}
    return f, info


# ---------------------------------------------------------------------------- models
def make_model(kind: str, seed: int):
    if kind == "rf":
        return RandomForestClassifier(n_estimators=500, min_samples_leaf=5, max_features="sqrt",
                                      random_state=seed, n_jobs=-1)
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))


def spatial_groups(xy: np.ndarray, seed: int) -> np.ndarray:
    return KMeans(n_clusters=N_CLUSTERS, n_init=10, random_state=seed).fit_predict(xy)


def run_cv(d: pd.DataFrame, xy: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, dict, pd.DataFrame]:
    y = d.target.values
    folds, imps, groups_used = [], [], {}
    oof = {s: np.zeros(len(d)) for s in FEATURE_SETS}  # RF spatial-CV probabilities, averaged over repeats
    for rep in range(N_REPEATS):
        groups = spatial_groups(xy, rep)
        groups_used[rep] = groups
        schemes = {
            "spatial": list(GroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=rep).split(d, y, groups)),
            "random": list(StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=rep).split(d, y)),
        }
        for scheme, splits in schemes.items():
            for k, (tr, te) in enumerate(splits):
                base = {"cv": scheme, "repeat": rep, "fold": k, "n_test": len(te), "pos_test": int(y[te].sum())}
                if len(np.unique(y[te])) < 2:
                    folds.append({**base, "model": "skipped (one class)", "features": "", "auc": np.nan})
                    continue
                # single-variable baselines: AUC of the raw value, no fitting
                for col, name in (("sfha_share", "FEMA 100-yr share only"), ("nri_inland", "NRI inland score only")):
                    folds.append({**base, "model": name, "features": "-",
                                  "auc": roc_auc_score(y[te], d[col].values[te]), "brier": np.nan})
                for fs, cols in FEATURE_SETS.items():
                    X = d[cols].values
                    for kind in ("rf", "logit"):
                        m = make_model(kind, rep).fit(X[tr], y[tr])
                        p = m.predict_proba(X[te])[:, 1]
                        folds.append({**base, "model": {"rf": "Random forest", "logit": "Logistic regression"}[kind],
                                      "features": fs, "auc": roc_auc_score(y[te], p),
                                      "brier": brier_score_loss(y[te], p)})
                        if kind == "rf" and scheme == "spatial":
                            oof[fs][te] += p / N_REPEATS
                            m.set_params(n_jobs=1)  # small test folds: threads cost more than they save
                            pi = permutation_importance(m, X[te], y[te], scoring="roc_auc",
                                                        n_repeats=PERM_REPEATS, random_state=rep, n_jobs=1)
                            for j, c in enumerate(cols):
                                imps.append({"features": fs, "repeat": rep, "fold": k, "feature": c,
                                             "auc_drop": pi.importances_mean[j]})
        print(f"repeat {rep + 1}/{N_REPEATS} done", flush=True)
    return pd.DataFrame(folds), pd.DataFrame(imps), oof, pd.DataFrame(groups_used)


# ---------------------------------------------------------------------------- figures
def save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"wrote outputs/figures/{name}.png/.svg")


def fig_importance(s: pd.DataFrame, auc: pd.DataFrame) -> None:
    """s: importance summary with columns features, feature, mean, std (as in phase9_importance.csv)."""
    order = (s[s.features == "B"].sort_values("mean").feature.tolist())
    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    yy = np.arange(len(order))
    h = 0.26
    names = {"A": "physical + FEMA map", "B": "set A + NRI", "P": "physical only"}
    # categorical slots in fixed order: A blue, B orange, P aqua; top to bottom within each predictor
    for off, fs, col in ((h + 0.02, "A", BLUE), (0.0, "B", ORANGE), (-h - 0.02, "P", AQUA)):
        r = s[s.features == fs].set_index("feature").reindex(order)
        a = auc[(auc.cv == "spatial") & (auc.model == "Random forest") & (auc.features == fs)].iloc[0]
        lab = f"Set {fs}: {names[fs]} (spatial-CV AUC {a['mean']:.2f})"
        ax.barh(yy + off, r["mean"].fillna(0), height=h, color=col, label=lab, edgecolor="white", linewidth=1)
        ok = r["mean"].notna()
        ax.errorbar(r["mean"][ok], (yy + off)[ok.values], xerr=r["std"][ok], fmt="none", ecolor=INK2,
                    elinewidth=0.8, capsize=0)
    ax.set_yticks(yy, [LABELS[c] for c in order], fontsize=8)
    ax.axvline(0, color=AXIS, linewidth=0.8)
    ax.set_xlabel("Drop in held-out AUC when the predictor is shuffled (mean ± SD over folds)")
    ax.grid(axis="x", color="#e7e7e7", linewidth=0.6)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("Which public predictors carry the random forest's skill (spatial cross-validation)",
                 fontsize=9, loc="left")
    save(fig, "phase9_ml_importance")


def fig_map(tracts: gpd.GeoDataFrame, ml: pd.DataFrame) -> None:
    g = tracts[["GEOID", "geometry"]].merge(ml[["GEOID", "ml_estimate", "ml_in_cv"]], on="GEOID")
    bins = [0, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0001]
    ramp = BLUE_RAMP[:1] + BLUE_RAMP[2:]  # 6 classes
    g["cls"] = pd.cut(g.ml_estimate, bins, right=False, labels=False)
    fig, ax = plt.subplots(figsize=(6.6, 4.6))
    for i, col in enumerate(ramp):
        sub = g[g.cls == i]
        if len(sub):
            sub.plot(ax=ax, color=col, edgecolor="white", linewidth=0.15)
    g[g.ml_estimate.isna()].plot(ax=ax, color="#eeeeee", edgecolor="white", linewidth=0.15)
    g[~g.ml_in_cv & g.ml_estimate.notna()].boundary.plot(ax=ax, color=INK2, linewidth=0.3, linestyle=":")
    ax.set_axis_off()
    from matplotlib.patches import Patch
    names = ["< 10%", "10–20%", "20–35%", "35–50%", "50–70%", "≥ 70%"]
    handles = [Patch(color=c, label=n) for c, n in zip(ramp, names)]
    handles.append(Patch(color="#eeeeee", label="No estimate (no homes)"))
    ax.legend(handles=handles, title="Model estimate", frameon=False, fontsize=7, title_fontsize=8,
              loc="center left", bbox_to_anchor=(1.0, 0.5))
    ax.set_title("Model estimate: likelihood that a tract has a high flood-claims history\n"
                 "(random forest, set A; out-of-fold under spatial cross-validation)", fontsize=9, loc="left")
    fig.text(0.01, 0.0, "An estimate from public data, not an official flood determination. Dotted outlines: "
             "tracts with < 50 residential parcels, predicted by the model fitted to all eligible tracts.",
             fontsize=7, color=INK2, ha="left", va="top")
    save(fig, "phase9_ml_estimate_map")


# ---------------------------------------------------------------------------- main
def redraw_figures() -> int:
    """Redraw the two figures from the saved outputs, without rerunning the model."""
    tracts = gpd.read_parquet(PROCESSED / "tracts_risk.parquet").to_crs(CRS).reset_index(drop=True)
    ml = pd.read_csv(ROOT / "data" / "derived" / "ml_estimate.csv", dtype={"GEOID": str})
    fig_importance(pd.read_csv(TABLES / "phase9_importance.csv"), pd.read_csv(TABLES / "phase9_auc.csv"))
    fig_map(tracts, ml)
    return 0


def main() -> int:
    if "--figures" in sys.argv[1:]:
        return redraw_figures()
    rule = HiddenRiskRule()
    tracts = gpd.read_parquet(PROCESSED / "tracts_risk.parquet").to_crs(CRS).reset_index(drop=True)
    thr = claims_threshold(tracts, rule)
    cover = hu4_coverage(tracts)
    print(f"HU4 1204 covers {cover:.5%} of the county", flush=True)
    feats, info = build_features(tracts)
    info["hu4_1204_county_share"] = cover

    t = tracts.set_index("GEOID").loc[feats.GEOID]
    feats["res_parcels"] = t.res_parcels.values
    feats["claims_all_per1k"] = t.claims_all_per1k.values
    feats["eligible"] = feats.res_parcels >= rule.min_parcels
    feats["target"] = (feats.eligible & (feats.claims_all_per1k >= thr)).astype(int)
    all_cols = sorted(set(sum(FEATURE_SETS.values(), [])))
    complete = feats[all_cols].notna().all(axis=1)
    d = feats[feats.eligible & complete].reset_index(drop=True)
    dropped = int((feats.eligible & ~complete).sum())
    print(f"modelled tracts: {len(d)} ({int(d.target.sum())} positive); eligible but incomplete: {dropped}")

    cent = tracts.set_index("GEOID").loc[d.GEOID].geometry.centroid
    xy = np.column_stack([cent.x, cent.y])
    folds, imps, oof, groups = run_cv(d, xy)

    ok = folds[folds.auc.notna()]
    auc = (ok.groupby(["cv", "model", "features"]).auc.agg(["mean", "std", "min", "max", "count"])
           .reset_index().rename(columns={"count": "folds"}))
    brier = ok.groupby(["cv", "model", "features"]).brier.mean().rename("brier_mean").reset_index()
    auc = auc.merge(brier, on=["cv", "model", "features"])
    auc["cv"] = pd.Categorical(auc.cv, ["spatial", "random"])
    auc = auc.sort_values(["cv", "features", "mean"], ascending=[True, True, False]).reset_index(drop=True)
    auc["cv"] = auc.cv.astype(str)
    imp = (imps.groupby(["features", "feature"]).auc_drop.agg(["mean", "std"]).reset_index()
           .sort_values(["features", "mean"], ascending=[True, False]))

    # standardized logistic coefficients (direction of association), full fit on all modelled tracts
    coefs = []
    for fs, cols in FEATURE_SETS.items():
        m = make_model("logit", 0).fit(d[cols].values, d.target.values)
        for c, b in zip(cols, m[-1].coef_[0]):
            coefs.append({"features": fs, "feature": c, "std_coef": b})
    coefs = pd.DataFrame(coefs)

    # map layer: out-of-fold estimate for modelled tracts; tracts outside the modelled set get the
    # prediction of a model fitted on all modelled tracts (flagged ml_in_cv = False)
    cols = FEATURE_SETS[MAP_SET]
    full = make_model("rf", 0).fit(d[cols].values, d.target.values)
    ml = feats[["GEOID"]].copy()
    ml["ml_in_cv"] = ml.GEOID.isin(d.GEOID)
    ml["ml_estimate"] = np.nan
    pred_ok = feats[cols].notna().all(axis=1) & ~ml.ml_in_cv & (feats.grid_cells > 0)
    ml.loc[pred_ok, "ml_estimate"] = full.predict_proba(feats.loc[pred_ok, cols].values)[:, 1]
    ml = ml.set_index("GEOID")
    ml.loc[d.GEOID, "ml_estimate"] = oof[MAP_SET]
    ml = ml.reset_index()
    for fs in FEATURE_SETS:
        ml[f"oof_rf_{fs}"] = ml.GEOID.map(dict(zip(d.GEOID, oof[fs])))

    out = feats.merge(ml, on="GEOID")
    out.to_parquet(PROCESSED / "ml_tracts.parquet", index=False)
    derived = ROOT / "data" / "derived"
    derived.mkdir(parents=True, exist_ok=True)
    ml[["GEOID", "ml_estimate", "ml_in_cv"]].to_csv(derived / "ml_estimate.csv", index=False, float_format="%.4f")
    feats[["GEOID", "res_parcels", "eligible", "claims_all_per1k", "target"] + all_cols].to_csv(
        TABLES / "phase9_features.csv", index=False, float_format="%.6g")
    folds.to_csv(TABLES / "phase9_auc_folds.csv", index=False, float_format="%.6g")
    auc.to_csv(TABLES / "phase9_auc.csv", index=False, float_format="%.6g")
    imp.to_csv(TABLES / "phase9_importance.csv", index=False, float_format="%.6g")
    coefs.to_csv(TABLES / "phase9_logit_coef.csv", index=False, float_format="%.6g")

    fig_importance(imp, auc)
    fig_map(tracts, ml)

    # how the estimate relates to the rule's tracts (descriptive)
    est = out[out.ml_in_cv]
    top = est.ml_estimate >= est.ml_estimate.quantile(0.75)
    overlap = {
        "positives_in_top_quartile": float((top & (est.target == 1)).sum() / max(1, (est.target == 1).sum())),
        "top_quartile_tracts": int(top.sum()),
        "top_quartile_positive_share": float(est.target[top].mean()),
    }
    write_note(info, d, dropped, thr, auc, imp, coefs, overlap, groups)
    return 0


def write_note(info, d, dropped, thr, auc, imp, coefs, overlap, groups) -> None:
    import sklearn
    a = auc.set_index(["cv", "model", "features"])
    rfA, rfB = a.loc[("spatial", "Random forest", "A")], a.loc[("spatial", "Random forest", "B")]
    rfP, sf = a.loc[("spatial", "Random forest", "P")], a.loc[("spatial", "FEMA 100-yr share only", "-")]
    sizes = groups.apply(lambda g: pd.Series(g).value_counts().agg(["min", "max"])).T
    show = auc.copy()
    show["AUC"] = show.apply(lambda r: f"{r['mean']:.3f} ± {r['std']:.3f}", axis=1)
    show["range"] = show.apply(lambda r: f"{r['min']:.2f}–{r['max']:.2f}", axis=1)
    show["Brier"] = show.brier_mean.map(lambda v: "" if np.isnan(v) else f"{v:.3f}")
    show = show[["cv", "model", "features", "AUC", "range", "Brier", "folds"]]
    im = imp.copy()
    im["feature"] = im.feature.map(LABELS)
    im["AUC drop"] = im.apply(lambda r: f"{r['mean']:.3f} ± {r['std']:.3f}", axis=1)
    im = im[["features", "feature", "AUC drop"]]
    co = coefs.pivot(index="feature", columns="features", values="std_coef").reindex(
        list(dict.fromkeys(sum(FEATURE_SETS.values(), []))))
    co.index = co.index.map(LABELS)
    co = co.reset_index().rename(columns={"P": "set P", "A": "set A", "B": "set B"})[["feature", "set P", "set A", "set B"]]

    lines = [
        "# Phase 9 (optional): model estimate of flood-claims likelihood", "",
        "_Generated by `src/09_ml_optional.py`. Every number below is computed by the script._", "",
        "## Set-up", "",
        f"- Unit: 2020 census tracts with ≥ 50 residential parcels and complete predictors: **{len(d)} tracts**, "
        f"**{int(d.target.sum())} positive** ({d.target.mean():.1%}). Eligible tracts dropped for missing "
        f"predictors: {dropped}.",
        f"- Target: NFIP claims per 1,000 residential parcels ≥ {thr:.1f} (P75, the claims trigger of the "
        "hidden-risk rule).",
        f"- Grid: {info['grid_cols']:,} × {info['grid_rows']:,} cells of {info['cell_m']:g} m in EPSG:3081. "
        f"DEM cells missing inside the county: {info['dem_cells_missing_in_county']:.3%}; impervious cells "
        f"missing: {info['imperv_cells_missing_in_county']:.3%}.",
        f"- Streams: {info['nhd_flowlines']:,} NHD flowlines (StreamRiver, ArtificialPath, CanalDitch, "
        f"Drainageway, Connector) from HU4 1204, which covers {info['hu4_1204_county_share']:.4%} of the county.",
        "- Height above nearest stream = DEM minus the DEM value of the nearest stream cell (straight-line "
        "nearest, not flow-routed). It is a simple proxy for HAND, not HAND itself.",
        f"- Feature set A ({len(FEATURE_SETS['A'])}): " + ", ".join(LABELS[c] for c in FEATURE_SETS["A"]) + ".",
        "- Feature set B: set A plus the NRI inland and coastal flood risk scores. Feature set P: the "
        "physical predictors of set A only (no FEMA map, no NRI).",
        f"- Spatial CV: tract centroids → {N_CLUSTERS} k-means clusters (size {int(sizes['min'].min())}–"
        f"{int(sizes['max'].max())} tracts); whole clusters held out in {N_FOLDS} folds; repeated with "
        f"{N_REPEATS} seeds. Random CV: stratified {N_FOLDS}-fold, same seeds.",
        "- Random forest: 500 trees, min 5 tracts per leaf, √p features per split. Logistic regression: "
        "standardized predictors, no penalty tuning.",
        f"- Package versions: scikit-learn {sklearn.__version__}, rasterio {rasterio.__version__} "
        f"(GDAL {rasterio.__gdal_version__}).", "",
        "## Held-out AUC", "",
        *md_table(show),
        f"Main result: under spatial CV, the random forest reaches AUC **{rfA['mean']:.3f} ± {rfA['std']:.3f}** "
        f"without the NRI (set A), **{rfB['mean']:.3f} ± {rfB['std']:.3f}** with it (set B) and "
        f"**{rfP['mean']:.3f} ± {rfP['std']:.3f}** from physical predictors alone (set P). The FEMA 100-year "
        f"share on its own scores **{sf['mean']:.3f} ± {sf['std']:.3f}**. "
        "The gap between random and spatial CV is the optimism that spatial leakage would add.", "",
        "## Permutation importance (random forest, held-out folds, spatial CV)", "",
        "Drop in held-out AUC when one predictor is shuffled; mean ± SD over "
        f"{N_FOLDS * N_REPEATS} folds. Correlated predictors share credit, so a low value does not mean a "
        "predictor is unrelated to claims.", "",
        *md_table(im),
        "## Direction of association (standardized logistic coefficients, full fit)", "",
        *md_table(co),
        "## Model estimate vs the claims trigger", "",
        f"- Of the {overlap['top_quartile_tracts']} tracts with the highest quarter of the out-of-fold "
        f"estimate (set {MAP_SET}), {overlap['top_quartile_positive_share']:.1%} are claims-trigger tracts "
        f"(base rate {d.target.mean():.1%}).",
        f"- Share of all claims-trigger tracts that fall in that top quarter: "
        f"{overlap['positives_in_top_quartile']:.1%}.", "",
        "## Map layer", "",
        f"The web map's \"Model estimate\" layer shows the set-{MAP_SET} random-forest probability. For the "
        "modelled tracts it is the out-of-fold value averaged over the 5 repeats (no tract is scored by a "
        "model that saw it). Tracts with < 50 residential parcels get the prediction of a model fitted on all "
        "modelled tracts. Set A is mapped because it does not use the NRI, which the hidden-risk rule "
        "already uses.", "",
        "## Caveats", "",
        "- The estimate predicts a tract's past claims history, not the future flood chance of any home.",
        "- Claims depend on insurance take-up as well as flooding; tracts with few policies can look safe.",
        "- The NRI's inland flood score is partly built from historic losses, so set B is not fully "
        "independent of the target.",
        "- The FEMA-map shares carry part of the FEMA map's own age and limits.",
        "- Tract averages hide within-tract differences; this is not a parcel-level prediction and not an "
        "official flood determination.", "",
        "Figures: `outputs/figures/phase9_ml_importance.png`, `outputs/figures/phase9_ml_estimate_map.png`.",
    ]
    (NOTES / "phase9_ml.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (TABLES / "phase9_build.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print("wrote outputs/notes/phase9_ml.md")


if __name__ == "__main__":
    sys.exit(main())
