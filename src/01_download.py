"""Phase 1 - download all raw datasets with checksums and download dates.

Usage:
    python src/01_download.py                 # download everything (skips files already verified)
    python src/01_download.py --only nri nfip # download a subset
    python src/01_download.py --force         # re-download even if present
    python src/01_download.py --nfhl-fallback esri   # see NFHL note below
    python src/01_download.py --only dem nhd nlcd    # Phase 9 (optional model) predictors
    python src/01_download.py --only nfip_policies   # NFIP policies (2.5 GB) for src/06_policies.py
    python src/01_download.py --only hcfcd_buyouts   # HCFCD buyout lots for src/06_buyouts.py

Every file is written to data/raw/<dataset>/ and logged to data/download_manifest.csv
(tracked in git) with URL, UTC download time, byte size, SHA-256 and server Last-Modified.

NFHL note: the official FEMA hosts (msc.fema.gov, hazards.fema.gov) refuse connections from
some non-US networks. The official Map Service Center product is always tried first. Only if
it fails AND --nfhl-fallback esri is given, the script pages the Harris County (DFIRM_ID 48201C)
features from Esri's Living Atlas "USA Flood Hazard Areas" layer, a redistribution of the NFHL.
That fallback is recorded as such in the manifest and is for development only; headline results
for publication must be produced from the official FEMA product (e.g. via the GitHub Actions
workflow .github/workflows/fetch-nfhl.yml, which runs on a US runner).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "download_manifest.csv"
# Use the library's default User-Agent: www.fema.gov's firewall returned 403 for a custom descriptive
# User-Agent string on 2026-12-13, while the default python-requests one is accepted.
USER_AGENT = requests.utils.default_user_agent()

# Every URL below was checked against the live server on 2026-12-13 (see DATA_SOURCES.md).
SOURCES: dict[str, list[dict]] = {
    "hcad": [
        # Dated snapshot (not the moving Parcels.zip) so results are reproducible.
        {"url": "https://download.hcad.org/data/GIS/Parcels_2026_Oct.zip", "file": "Parcels_2026_Oct.zip"},
        {"url": "https://download.hcad.org/data/CAMA/2026/Real_acct_owner.zip", "file": "Real_acct_owner_2026.zip"},
        {"url": "https://download.hcad.org/data/CAMA/2026/Code_description_real.zip", "file": "Code_description_real_2026.zip"},
    ],
    "nfhl": [
        {"url": "https://msc.fema.gov/portal/downloadProduct?productID=NFHL_48201C", "file": "NFHL_48201C.zip"},
    ],
    "nri": [
        {"url": "https://www.fema.gov/about/reports-and-data/openfema/nri/v120/NRI_Table_CensusTracts.zip",
         "file": "NRI_Table_CensusTracts_v120.zip"},
    ],
    "nfip": [
        {"url": "https://www.fema.gov/about/reports-and-data/openfema/v3/NfipClaimsV3.parquet", "file": "NfipClaimsV3.parquet"},
    ],
    "tiger": [
        {"url": "https://www2.census.gov/geo/tiger/TIGER2020/TRACT/tl_2020_48_tract.zip", "file": "tl_2020_48_tract.zip"},
        {"url": "https://www2.census.gov/geo/tiger/TIGER2010/TRACT/2010/tl_2010_48201_tract10.zip", "file": "tl_2010_48201_tract10.zip"},
        {"url": "https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/tab20_tract20_tract10_natl.txt",
         "file": "tab20_tract20_tract10_natl.txt"},
    ],
    # OpenFEMA NFIP Redacted Policies v3 (all US, 2.5 GB parquet; filtered locally to Harris County by censusGeoid).
    # Optional: used only by src/06_policies.py (claims per policy, insurance take-up). URL checked 2026-12-15.
    "nfip_policies": [
        {"url": "https://www.fema.gov/about/reports-and-data/openfema/v3/NfipPoliciesV3.parquet", "file": "NfipPoliciesV3.parquet"},
    ],
    # Copernicus EMS Rapid Mapping activation EMSR229 (Hurricane Harvey), AOI01 Houston, delineation v2:
    # observed flood extent from COSMO-SkyMed imagery of 2017-08-28. Used by src/06_validation_harvey.py for the
    # parcel-level check. URL checked 2026-12-15.
    "harvey_extent": [
        {"url": "https://cems-mapping-website.s3.eu-west-1.amazonaws.com/static/activations/EMSR229/"
                "EMSR229_01HOUSTON_01DELINEATION_MAP_v2_vector.zip",
         "file": "EMSR229_01HOUSTON_01DELINEATION_MAP_v2_vector.zip"},
    ],
    # USGS Harvey flood-inundation mapping, San Jacinto River basin (doi:10.5066/F7VH5N3N, ScienceBase child item
    # 5aa023ebe4b0b1c392e6881b): observed extent polygon interpolated from high-water marks, the mapped boundary and
    # the HWMs used. Covers north Harris County only. Used by src/06_validation_harvey.py. URL checked 2026-12-16.
    # USGS STN high-water marks for Harvey (event 180) in Harris County, from the USGS Water Data STN services API.
    "usgs_harvey": [
        {"url": "https://www.sciencebase.gov/catalog/file/get/5aa023ebe4b0b1c392e6881b"
                "?f=__disk__c4%2F79%2Fd2%2Fc479d287669e38d030391d37e680c8f1298ebd0f",
         "file": "San_Jacinto.zip"},
        {"url": "https://api.waterdata.usgs.gov/stnservices/hwms/filteredhwms/"
                "?event=180&states=TX&county=Harris%20County&format=json",
         "file": "stn_hwms_harvey_harris.json"},
    ],
    # Harris County Flood Control District right-of-way layer, buyout lots only (PROGRAM LIKE 'BUYOUT%'). Paged from
    # the ArcGIS FeatureServer with a fixed field list: no owner/grantor, deed or legal-description fields are
    # requested. No licence is stated by HCFCD; used only to identify bought-out lots, and only counts are published
    # (src/06_buyouts.py). The service is live, so the checksum in the manifest pins the copy used. Checked 2026-12-16.
    "hcfcd_buyouts": [
        {"url": "https://services2.arcgis.com/nLl0k0Mja5hnSeSl/arcgis/rest/services/HCFCD_All_ROW/FeatureServer/0",
         "file": "hcfcd_buyout_lots.geojson",
         "arcgis": {"where": "PROGRAM LIKE 'BUYOUT%'",
                    "fields": "OBJECTID,PROGRAM,TAXIDNO,DATE_EXE,ACQUIRED,HISTORICAL"}},
    ],
    # Addicks and Barker reservoirs (optional; src/06_reservoirs.py checks whether the parcels inside the Copernicus
    # radar extent lie in the reservoir flood pools). HCFCD "Addicks and Barker Reservoirs Government Owned Land
    # Boundaries" (HCFCD_FWS_Boundary layer 1; "Available for Distribution - No Constraints"), and the USGS gauge
    # records of reservoir water-surface elevation (parameter 62615, feet above NAVD88) for the Harvey period.
    # Checked 2026-12-16.
    "reservoirs": [
        {"url": "https://services2.arcgis.com/nLl0k0Mja5hnSeSl/arcgis/rest/services/HCFCD_FWS_Boundary/FeatureServer/1",
         "file": "addicks_barker_government_owned_land.geojson",
         "arcgis": {"where": "1=1", "fields": "OBJECTID,NAME"}},
        {"url": "https://waterservices.usgs.gov/nwis/iv/?format=rdb&sites=08073000"
                "&startDT=2017-08-26&endDT=2017-09-10&siteStatus=all",
         "file": "usgs_08073000_addicks_pool_2017.rdb"},
        {"url": "https://waterservices.usgs.gov/nwis/iv/?format=rdb&sites=08072500"
                "&startDT=2017-08-26&endDT=2017-09-10&siteStatus=all",
         "file": "usgs_08072500_barker_pool_2017.rdb"},
        # USACE Galveston District, Buffalo Bayou and Tributaries Resiliency Study: reservoir watersheds (used to keep
        # the DEM-derived Harvey pools upstream of the dams). Public layers, USACE no-warranty disclaimer.
        {"url": "https://services5.arcgis.com/1Q69X8bhNiDzwAVJ/arcgis/rest/services/BBTRS_Study_Area_Map/FeatureServer/5",
         "file": "usace_addicks_watershed.geojson", "arcgis": {"where": "1=1", "fields": "OBJECTID,WTSHNAME"}},
        {"url": "https://services5.arcgis.com/1Q69X8bhNiDzwAVJ/arcgis/rest/services/BBTRS_Study_Area_Map/FeatureServer/4",
         "file": "usace_barker_watershed.geojson", "arcgis": {"where": "1=1", "fields": "OBJECTID,WTSHNAME"}},
    ],
    # ---- Phase 9 (optional model) predictors. URLs checked 2026-12-15.
    # USGS 3DEP 1 arc-second DEM, the four 1x1 degree tiles covering Harris County (29-31 N, 94-96 W).
    # Dated file names under historical/ are fixed snapshots (the current/ copies are replaced in place).
    "dem": [
        {"url": f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/historical/{t}/USGS_1_{t}_20260623.tif",
         "file": f"USGS_1_{t}_20260623.tif"}
        for t in ("n30w095", "n30w096", "n31w095", "n31w096")
    ],
    # USGS National Hydrography Dataset, HU4 1204 (Galveston Bay-San Jacinto) file geodatabase.
    "nhd": [
        {"url": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHD/HU4/GDB/NHD_H_1204_HU4_GDB.zip",
         "file": "NHD_H_1204_HU4_GDB.zip"},
    ],
    # NLCD 2021 percent developed imperviousness (30 m, EPSG:5070), Harris County window cut by the
    # MRLC WCS 2.0.1 service (native grid, no resampling: the subset edges sit on pixel edges).
    "nlcd": [
        {"url": "https://www.mrlc.gov/geoserver/ows?service=WCS&version=2.0.1&request=GetCoverage"
                "&coverageId=mrlc_download__NLCD_2021_Impervious_L48"
                "&subset=X(-2985,114615)&subset=Y(705375,795255)&format=image/geotiff",
         "file": "NLCD_2021_Impervious_Harris.tif"},
    ],
}
# Optional datasets are only downloaded when named with --only (the core pipeline does not need them).
OPTIONAL = {"dem", "nhd", "nlcd", "nfip_policies", "hcfcd_buyouts", "reservoirs"}

ESRI_NFHL_LAYER = ("https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/"
                   "USA_Flood_Hazard_Reduced_Set_gdb/FeatureServer/0")
ESRI_FIELDS = "DFIRM_ID,VERSION_ID,FLD_AR_ID,STUDY_TYP,FLD_ZONE,ZONE_SUBTY,SFHA_TF,SOURCE_CIT"

MANIFEST_FIELDS = ["dataset", "file", "url", "downloaded_utc", "bytes", "sha256",
                   "server_last_modified", "note"]


# ---------------------------------------------------------------------------- helpers
def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def load_manifest() -> dict[tuple[str, str], dict]:
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(newline="", encoding="utf-8") as f:
        return {(r["dataset"], r["file"]): r for r in csv.DictReader(f)}


def save_manifest(rows: dict[tuple[str, str], dict]) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        for key in sorted(rows):
            w.writerow({k: rows[key].get(k, "") for k in MANIFEST_FIELDS})


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def stream_download(url: str, dest: Path, retries: int = 5) -> requests.structures.CaseInsensitiveDict:
    """Download url to dest with resume (HTTP Range) and retries. Returns final response headers."""
    part = dest.with_suffix(dest.suffix + ".part")
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    for attempt in range(1, retries + 1):
        have = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            with session.get(url, stream=True, timeout=(30, 120), headers=headers, allow_redirects=True) as r:
                if r.status_code == 416:  # already complete
                    break
                r.raise_for_status()
                mode = "ab" if (have and r.status_code == 206) else "wb"
                total = r.headers.get("Content-Range", "").split("/")[-1] or r.headers.get("Content-Length")
                total = int(total) if total and total.isdigit() else None
                done = have if mode == "ab" else 0
                last_print = 0.0
                with part.open(mode) as f:
                    for block in r.iter_content(chunk_size=1 << 20):
                        f.write(block)
                        done += len(block)
                        if time.time() - last_print > 5:
                            pct = f"{100 * done / total:5.1f}%" if total else ""
                            print(f"    {dest.name}: {done / 1e6:8.1f} MB {pct}", flush=True)
                            last_print = time.time()
                if total is None or done >= total:
                    part.replace(dest)
                    return r.headers
                raise IOError(f"incomplete: {done} of {total} bytes")
        except (requests.RequestException, IOError) as e:
            print(f"    attempt {attempt}/{retries} failed: {e}", flush=True)
            if attempt == retries:
                raise
            time.sleep(min(60, 5 * attempt))
    part.replace(dest)
    return requests.structures.CaseInsensitiveDict()


def check_payload(dest: Path) -> None:
    """Fail loudly if a server returned an HTML error page instead of data."""
    if dest.suffix == ".zip":
        if not zipfile.is_zipfile(dest):
            raise ValueError(f"{dest.name} is not a valid zip (server may have returned an HTML page)")
        with zipfile.ZipFile(dest) as z:
            bad = z.testzip()
            if bad:
                raise ValueError(f"{dest.name}: corrupt member {bad}")
    elif dest.suffix == ".parquet":
        with dest.open("rb") as f:
            head = f.read(4)
            f.seek(-4, 2)
            tail = f.read(4)
        if head != b"PAR1" or tail != b"PAR1":
            raise ValueError(f"{dest.name} is not a valid parquet file")
    elif dest.suffix == ".json":
        json.loads(dest.read_text(encoding="utf-8"))  # raises if the server returned HTML
    elif dest.suffix == ".tif":
        with dest.open("rb") as f:
            if f.read(4) not in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
                raise ValueError(f"{dest.name} is not a TIFF (server may have returned an error page)")


# ---------------------------------------------------------------------------- NFHL fallback
def esri_nfhl_fallback(dest: Path) -> dict:
    """Page Harris County NFHL flood-hazard polygons from Esri's Living Atlas layer (dev fallback)."""
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    where = "DFIRM_ID='48201C'"
    ids = s.get(f"{ESRI_NFHL_LAYER}/query", params={"where": where, "returnIdsOnly": "true", "f": "json"},
                timeout=120).json()["objectIds"]
    ids.sort()
    print(f"    Esri fallback: {len(ids)} features for {where}")
    features = []
    step = 200
    for i in range(0, len(ids), step):
        chunk = ids[i:i + step]
        for attempt in range(5):
            try:
                r = s.post(f"{ESRI_NFHL_LAYER}/query", timeout=300, data={
                    "objectIds": ",".join(map(str, chunk)), "outFields": ESRI_FIELDS,
                    "returnGeometry": "true", "outSR": "4326", "geometryPrecision": "7", "f": "geojson"})
                r.raise_for_status()
                features.extend(r.json()["features"])
                break
            except (requests.RequestException, KeyError, ValueError) as e:
                print(f"    chunk {i}: retry {attempt + 1} ({e})")
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"Esri fallback failed at chunk starting {i}")
        if (i // step) % 10 == 0:
            print(f"    {len(features)}/{len(ids)} features", flush=True)
    if len(features) != len(ids):
        raise RuntimeError(f"expected {len(ids)} features, got {len(features)}")
    dest.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return {"url": f"{ESRI_NFHL_LAYER}/query?where={where}",
            "note": "DEV FALLBACK: Esri Living Atlas redistribution of FEMA NFHL (Esri Master License); "
                    "official MSC product unreachable. Not for publication results."}


# ---------------------------------------------------------------------------- ArcGIS FeatureServer query
def arcgis_fetch(layer: str, where: str, fields: str, dest: Path) -> str:
    """Page a FeatureServer layer (ordered by OBJECTID) to GeoJSON in EPSG:4326 with only `fields`."""
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    q = f"{layer}/query"
    n = s.get(q, params={"where": where, "returnCountOnly": "true", "f": "json"}, timeout=120).json()["count"]
    features, step = [], 1000
    for off in range(0, n, step):
        for attempt in range(5):
            try:
                r = s.get(q, timeout=300, params={
                    "where": where, "outFields": fields, "orderByFields": "OBJECTID", "resultOffset": off,
                    "resultRecordCount": step, "returnGeometry": "true", "outSR": "4326", "geometryPrecision": "7",
                    "f": "geojson"})
                r.raise_for_status()
                features.extend(r.json()["features"])
                break
            except (requests.RequestException, KeyError, ValueError) as e:
                print(f"    offset {off}: retry {attempt + 1} ({e})")
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"ArcGIS query failed at offset {off}")
    if len(features) != n:
        raise RuntimeError(f"expected {n} features, got {len(features)}")
    dest.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    print(f"    {n} features")
    return f"{q}?where={where}&outFields={fields}&orderByFields=OBJECTID&outSR=4326&f=geojson"


# ---------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=sorted(SOURCES), help="datasets to download")
    ap.add_argument("--force", action="store_true", help="re-download even if already verified")
    ap.add_argument("--nfhl-fallback", choices=["none", "esri"], default="none")
    args = ap.parse_args(argv)

    manifest = load_manifest()
    failures = []
    for dataset in args.only or [d for d in SOURCES if d not in OPTIONAL]:
        outdir = RAW / dataset
        outdir.mkdir(parents=True, exist_ok=True)
        for item in SOURCES[dataset]:
            dest = outdir / item["file"]
            key = (dataset, item["file"])
            prev = manifest.get(key)
            if dest.exists() and prev and not args.force:
                if sha256(dest) == prev["sha256"]:
                    print(f"[skip] {dataset}/{item['file']} already downloaded and checksum verified")
                    continue
                print(f"[warn] {dataset}/{item['file']} checksum differs from manifest; re-downloading")
            elif dest.exists() and not prev and not args.force:
                # e.g. NFHL zip obtained through the fetch-nfhl GitHub Actions workflow
                check_payload(dest)
                manifest[key] = {"dataset": dataset, "file": dest.name, "url": item["url"],
                                 "downloaded_utc": now_utc(), "bytes": dest.stat().st_size,
                                 "sha256": sha256(dest), "server_last_modified": "",
                                 "note": "file was present before this run (e.g. fetch-nfhl workflow artifact); "
                                         "adopted and checksummed, not re-downloaded"}
                save_manifest(manifest)
                print(f"[adopt] {dataset}/{item['file']} existing file recorded in manifest")
                continue
            print(f"[get ] {dataset}/{item['file']}  <- {item['url']}", flush=True)
            note = ""
            url = item["url"]
            try:
                if "arcgis" in item:
                    url = arcgis_fetch(item["url"], item["arcgis"]["where"], item["arcgis"]["fields"], dest)
                    headers = {}
                else:
                    headers = stream_download(url, dest)
                check_payload(dest)
                last_mod = headers.get("Last-Modified", "")
            except Exception as e:  # noqa: BLE001 - report and maybe fall back
                print(f"[FAIL] {dataset}/{item['file']}: {e}")
                for leftover in (dest, dest.with_suffix(dest.suffix + ".part")):
                    if dataset == "nfhl" and leftover.exists():
                        leftover.unlink()
                if dataset == "nfhl" and args.nfhl_fallback == "esri":
                    dest = outdir / "NFHL_48201C_S_FLD_HAZ_AR_esri.geojson"
                    key = (dataset, dest.name)
                    info = esri_nfhl_fallback(dest)
                    url, note, last_mod = info["url"], info["note"], ""
                else:
                    failures.append(f"{dataset}/{item['file']}: {e}")
                    continue
            manifest[key] = {"dataset": dataset, "file": dest.name, "url": url, "downloaded_utc": now_utc(),
                             "bytes": dest.stat().st_size, "sha256": sha256(dest),
                             "server_last_modified": last_mod, "note": note}
            save_manifest(manifest)
            print(f"[ ok ] {dest.name}: {dest.stat().st_size / 1e6:.1f} MB")

    if failures:
        print("\nFAILED downloads:\n  " + "\n  ".join(failures))
        if any(f.startswith("nfhl/") for f in failures):
            print("\nThe official FEMA host may be blocking your network. Options: run from a US network, "
                  "run the GitHub Actions workflow fetch-nfhl.yml, or re-run with --nfhl-fallback esri "
                  "(development only).")
        return 1
    print(f"\nManifest: {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
