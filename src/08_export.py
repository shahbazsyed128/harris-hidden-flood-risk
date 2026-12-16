"""Phase 8a - export web-map layers in EPSG:4326 for tippecanoe.

  data/processed/web/parcels.fgb   residential parcel polygons with compact codes (no IDs, owners or addresses)
      c  FEMA class (interior point): 0 SFHA_100YR, 1 ZONE_500YR, 2 MINIMAL
      h  hidden-risk flag (main definition): 0/1
      t  hidden-risk trigger: 0 none, 1 claims (2 NRI, 3 claims + NRI only if a rule with use_nri is exported)
      z  mapped FEMA zone at the interior point (e.g. AE, X, or "" when unmapped)
      g  2020 census tract GEOID (key into tracts.json)
  data/processed/web/tracts.fgb    2020 tracts with claims density and NRI rating (for the tract layer)
  web/data/tracts.json             tract metrics for popups, keyed by GEOID
  web/data/key_findings.json       copy of outputs/key_findings.json (Phase 5) for the Key findings panel
  web/data/sensitivity_summary.json  copy of outputs/sensitivity_summary.json (sensitivity grid) for the About dialog
  web/data/meta.json               build metadata (version from VERSION, commit, rule, thresholds, NFHL source,
                                   data versions, ACS vintage/table/retrieval date)
  web/data/renter_exposure.json    copy of data/derived/renter_exposure.json (renter extension), if present

Renter extension (optional; written by src/06_renter_exposure.py): when data/derived/renter_tracts.csv exists,
each tracts.json entry also gets
      rh, rh_moe  renter households (ACS B25003_003E) and 90% MOE     ro  occupied housing units
      rs, rs_moe  renter share of occupied units (0-1) and 90% MOE    rl  low reliability (CV > 30%)
      ht          hidden-risk tract (contains >= 1 hidden-risk parcel, main definition)
The map draws the renter layer from these values (matched on the tract GEOID), so the tiles do not change.

Parcel geometry (fallback if HCAD restricts redistribution of parcel outlines; default unchanged):
  PARCEL_GEOMETRY=polygons  (default) parcel polygons, as above
  PARCEL_GEOMETRY=points    one interior point per parcel instead of its outline (same attributes c,h,t,z,g);
                            the web map then draws circles instead of polygons
  PARCEL_GEOMETRY=none      no parcel layer at all; the map shows tracts only (claims density, triggers)
  e.g.  PARCEL_GEOMETRY=points python src/08_export.py && bash src/08_tiles.sh
The choice is written to web/data/meta.json ("parcel_geometry"), which the web map reads.

Model estimate (optional; written by src/09_ml_optional.py): when data/derived/ml_estimate.csv exists, each
tracts.json entry also gets
      me  model estimate (0-1) that the tract has a high flood-claims history (random forest, Phase 9)
      mc  true if the value is out-of-fold under spatial cross-validation; false for tracts with < 50 homes
          (predicted by the model fitted on all modelled tracts)
and meta.json gets "ml" (held-out AUC of the mapped model, from outputs/tables/phase9_auc.csv).
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone

import geopandas as gpd
import numpy as np
import pandas as pd

from common import INTERIM, PROCESSED, ROOT, TABLES, HiddenRiskRule, apply_rule, git_commit

WEB_DATA = ROOT / "web" / "data"
OUT = PROCESSED / "web"
CLASS_CODE = {"SFHA_100YR": 0, "ZONE_500YR": 1, "MINIMAL": 2}
TRIGGER_CODE = {"": 0, "claims only": 1, "NRI only": 2, "claims + NRI": 3}
PARCEL_GEOMETRY = os.environ.get("PARCEL_GEOMETRY", "polygons")
if PARCEL_GEOMETRY not in ("polygons", "points", "none"):
    raise SystemExit("PARCEL_GEOMETRY must be polygons, points or none")


def r(v, nd=1):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), nd)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    rule = HiddenRiskRule()

    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = gpd.read_parquet(PROCESSED / "tracts_risk.parquet")
    p = apply_rule(parcels, tracts.drop(columns="geometry"), rule)
    thr = p.attrs["claims_threshold"]

    src_file = "parcel_points.parquet" if PARCEL_GEOMETRY == "points" else "parcels_res.parquet"
    geom = gpd.read_parquet(INTERIM / src_file, columns=["LOWPARCELID", "geometry"])
    assert (geom.LOWPARCELID.values == p.LOWPARCELID.values).all(), "parcel order mismatch"
    zone = p.zone_point.where(p.zone_point != "<no mapped hazard>", "").fillna("")
    out = gpd.GeoDataFrame({
        "c": p.class_point.map(CLASS_CODE).astype("int32"),  # int32: tippecanoe reads FlatGeobuf int16 as text
        "h": p.hidden_risk.astype("int32"),
        "t": p.trigger.map(TRIGGER_CODE).astype("int32"),
        "z": zone.astype(str),
        "g": p.GEOID.astype(str),
    }, geometry=geom.geometry.values, crs=geom.crs).to_crs("EPSG:4326")
    if PARCEL_GEOMETRY == "none":
        (OUT / "parcels.fgb").unlink(missing_ok=True)
        print("PARCEL_GEOMETRY=none: no parcel layer written (tracts only)")
    else:
        out.to_file(OUT / "parcels.fgb", driver="FlatGeobuf", engine="pyogrio")
        print(f"parcels.fgb ({PARCEL_GEOMETRY}): {len(out):,} features, "
              f"{(OUT / 'parcels.fgb').stat().st_size / 1e6:.0f} MB")

    # tract layer + popup JSON
    trig = p.drop_duplicates("GEOID").set_index("GEOID")[["trig_claims", "trig_nri"]]
    t = tracts.join(trig, on="GEOID")
    t[["trig_claims", "trig_nri"]] = t[["trig_claims", "trig_nri"]].fillna(False)
    tl = gpd.GeoDataFrame({
        "g": t.GEOID, "d": t.claims_all_per1k.round(1), "n": t.res_parcels,
        "r": t.nri_flood_rating.fillna(""), "tc": t.trig_claims.astype("int32"), "tn": t.trig_nri.astype("int32"),
    }, geometry=t.geometry.values, crs=t.crs).to_crs("EPSG:4326")
    tl.to_file(OUT / "tracts.fgb", driver="FlatGeobuf", engine="pyogrio")

    tj = {}
    for row in t.itertuples():
        tj[row.GEOID] = {
            "parcels": int(row.res_parcels), "sfha_parcels": int(row.sfha_parcels),
            "claims": r(row.claims_all), "claims_2000": r(row.claims_2000p),
            "per1k": r(row.claims_all_per1k), "per1k_2000": r(row.claims_2000p_per1k),
            "paid_total": r(row.bldg_paid_total, 0), "paid_median": r(row.bldg_paid_median, 0),
            "nri_inland": row.IFLD_RISKR, "nri_coastal": row.CFLD_RISKR, "nri_flood": row.nri_flood_rating,
            "trig_claims": bool(row.trig_claims), "trig_nri": bool(row.trig_nri),
            "small": bool(row.res_parcels < rule.min_parcels),
        }
    renters = ROOT / "data" / "derived" / "renter_tracts.csv"
    if renters.exists():
        rt = pd.read_csv(renters, dtype={"GEOID": str}).set_index("GEOID")
        for g, d in tj.items():
            if g not in rt.index:
                continue
            x = rt.loc[g]
            d.update({"ro": int(x.occupied), "rh": int(x.renter), "rh_moe": r(x.renter_moe, 0),
                      "rs": r(x.renter_share, 4), "rs_moe": r(x.renter_share_moe, 4),
                      "rl": bool(x.low_reliability), "ht": bool(x.hidden_tract)})
    else:
        print("NOTE: data/derived/renter_tracts.csv not found (run src/06_renter_exposure.py); no renter layer data")
    ml_csv = ROOT / "data" / "derived" / "ml_estimate.csv"
    ml_meta = None
    if ml_csv.exists():
        me = pd.read_csv(ml_csv, dtype={"GEOID": str}).dropna(subset=["ml_estimate"]).set_index("GEOID")
        for g, d in tj.items():
            if g in me.index:
                d.update({"me": r(me.at[g, "ml_estimate"], 3), "mc": bool(me.at[g, "ml_in_cv"])})
        auc_csv = TABLES / "phase9_auc.csv"
        if auc_csv.exists():
            a = pd.read_csv(auc_csv)
            a = a[(a.cv == "spatial") & (a.model == "Random forest") & (a.features == "A")].iloc[0]
            ml_meta = {"model": "random forest, feature set A (terrain, streams, impervious, FEMA map shares)",
                       "validation": "spatial cross-validation (10 clusters, 5 folds, 5 repeats)",
                       "auc_mean": round(float(a["mean"]), 3), "auc_sd": round(float(a["std"]), 3)}
    else:
        print("NOTE: data/derived/ml_estimate.csv not found (run src/09_ml_optional.py); no model-estimate layer data")
    (WEB_DATA / "tracts.json").write_text(json.dumps(tj, separators=(",", ":")), encoding="utf-8")

    commit = git_commit()
    # key findings from Phase 5 (src/05_analysis.py), served next to meta.json for the "Key findings" panel
    kf = ROOT / "outputs" / "key_findings.json"
    if kf.exists():
        shutil.copyfile(kf, WEB_DATA / "key_findings.json")
    else:
        print("WARNING: outputs/key_findings.json not found (run src/05_analysis.py); the panel will be empty")
    # sensitivity grid summary (src/06_sensitivity_grid.py) for the About dialog's sensitivity note
    sg = ROOT / "outputs" / "sensitivity_summary.json"
    if sg.exists():
        shutil.copyfile(sg, WEB_DATA / "sensitivity_summary.json")
    else:
        print("WARNING: outputs/sensitivity_summary.json not found (run src/06_sensitivity_grid.py)")
    rx = ROOT / "data" / "derived" / "renter_exposure.json"
    acs = None
    if rx.exists():
        shutil.copyfile(rx, WEB_DATA / "renter_exposure.json")
        a = json.loads(rx.read_text(encoding="utf-8"))["acs"]
        acs = {k: a[k] for k in ("dataset", "vintage", "table", "method", "url", "retrieved_utc")}
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    dens = t.loc[t.res_parcels >= rule.min_parcels, "claims_all_per1k"]
    meta = {
        "version": version, "parcel_geometry": PARCEL_GEOMETRY,
        "built_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "commit": commit,
        "rule": rule.describe(), "claims_threshold_per1k": round(thr, 1), "min_parcels": rule.min_parcels,
        "nri_in_definition": rule.use_nri,  # False since December 2026: the NRI is shown for information only
        "nri_min": rule.nri_min, "nfhl_source": src["source"], "nfhl_official": src["official"],
        "parcels": int(len(out)), "hidden": int(out.h.sum()), "sfha": int((out.c == 0).sum()),
        "density_breaks": [round(float(dens.quantile(q)), 1) for q in (0.25, 0.5, 0.75, 0.9)],
        "data": {"parcels": "HCAD Parcels October 2026, tax year 2026 accounts",
                 "nfhl": "FEMA National Flood Hazard Layer, Harris County (48201C)",
                 "claims": "OpenFEMA FIMA NFIP Redacted Claims v3",
                 "nri": "FEMA National Risk Index v1.20 (December 2025), census tracts",
                 **({"acs": f"U.S. Census Bureau {acs['dataset']}, table {acs['table']} (Tenure), 2020 tracts"}
                    if acs else {})},
        "acs": acs,
        "ml": ml_meta,
    }
    (WEB_DATA / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"tracts.fgb + tracts.json ({len(tj)} tracts), meta.json; claims threshold {thr:.1f}")


if __name__ == "__main__":
    main()
