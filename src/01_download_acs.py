"""Phase 1 (renter extension) - ACS 5-year table B25003 (Tenure) for Harris County, TX census tracts.

Usage:
    python src/01_download_acs.py              # pinned vintage (ACS_VINTAGE below)
    python src/01_download_acs.py --force      # re-pull even if the file exists
    python src/01_download_acs.py --vintage 2025

Writes
  data/raw/acs_b25003.csv     one row per tract (2020 tract GEOID) plus one county row (GEOID 48201),
                              columns GEOID, B25003_001E, B25003_001M, B25003_002E, B25003_002M,
                              B25003_003E, B25003_003M
  data/raw/acs_b25003.json    vintage, table, source URL, retrieval method and UTC retrieval time
  data/download_manifest.csv  row (acs, acs_b25003.csv) with URL, time, size and SHA-256

Source. The Census Data API (api.census.gov) is used when the environment variable CENSUS_API_KEY is set; the
API has required a key since 2026, so without one the script reads the same published estimates from the
Census Bureau's ACS table-based summary file for the table (www2.census.gov, no key). Both are official Census
Bureau releases of the same estimates; the method used is recorded in acs_b25003.json and in the manifest.

Vintage. ACS 2020-2024 5-year (vintage 2024) was the latest 5-year release on 2026-12-15 (the API's 2025 acs5
dataset did not exist yet). It is pinned so the results are reproducible; the script prints a notice if a
newer 5-year vintage is published. 2020-2024 estimates use 2020 census tract boundaries, so they join to the
TIGER/Line 2020 tracts without a crosswalk.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = RAW / "acs_b25003.csv"
META = RAW / "acs_b25003.json"
ACS_VINTAGE = 2024
TABLE = "B25003"
STATE, COUNTY = "48", "201"
VARS = [f"{TABLE}_{i:03d}{s}" for i in (1, 2, 3) for s in ("E", "M")]
API = "https://api.census.gov/data/{y}/acs/acs5"
SUMMARY_FILE = ("https://www2.census.gov/programs-surveys/acs/summary_file/{y}/table-based-SF/data/5YRData/"
                "acsdt5y{y}-{t}.dat")

# reuse the manifest helpers of the main downloader
_spec = importlib.util.spec_from_file_location("dl", Path(__file__).with_name("01_download.py"))
dl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dl)


def latest_vintage(start: int) -> int | None:
    """Newest year (start, start+1, ...) whose ACS 5-year API dataset exists (discovery JSON needs no key)."""
    found = None
    for y in range(start, start + 4):
        try:
            if requests.get(API.format(y=y) + ".json", timeout=30).status_code == 200:
                found = y
        except requests.RequestException:
            pass
    return found


def from_api(y: int, key: str) -> tuple[list[dict], str]:
    rows = []
    for geo, extra in ((f"tract:*", {"in": f"state:{STATE} county:{COUNTY}"}), (f"county:{COUNTY}", {"in": f"state:{STATE}"})):
        params = {"get": ",".join(VARS), "for": geo, **extra, "key": key}
        r = requests.get(API.format(y=y), params=params, timeout=120)
        r.raise_for_status()
        head, *data = r.json()
        for rec in data:
            d = dict(zip(head, rec))
            geoid = d["state"] + d["county"] + d.get("tract", "")
            rows.append({"GEOID": geoid, **{v: d[v] for v in VARS}})
    return rows, API.format(y=y) + f"?get={','.join(VARS)}&for=tract:*&in=state:{STATE}%20county:{COUNTY}"


def from_summary_file(y: int) -> tuple[list[dict], str]:
    url = SUMMARY_FILE.format(y=y, t=TABLE.lower())
    r = requests.get(url, timeout=(30, 300), headers={"User-Agent": dl.USER_AGENT})
    r.raise_for_status()
    reader = csv.DictReader(io.StringIO(r.text), delimiter="|")
    tract_pre, county_id = f"1400000US{STATE}{COUNTY}", f"0500000US{STATE}{COUNTY}"
    rows = []
    for d in reader:
        gid = d["GEO_ID"]
        if gid.startswith(tract_pre) or gid == county_id:
            # summary-file names are B25003_E001; API names are B25003_001E
            rows.append({"GEOID": gid.split("US", 1)[1],
                         **{v: d[f"{TABLE}_{v[-1]}{v[-4:-1]}"] for v in VARS}})
    return rows, url


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vintage", type=int, default=ACS_VINTAGE)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)

    newest = latest_vintage(a.vintage)
    if newest and newest > a.vintage:
        print(f"[notice] a newer ACS 5-year vintage exists ({newest}); this build uses the pinned {a.vintage}")
    if OUT.exists() and META.exists() and not a.force:
        meta = json.loads(META.read_text(encoding="utf-8"))
        if meta.get("vintage") == a.vintage:
            print(f"[skip] {OUT.relative_to(ROOT)} (ACS {meta['dataset']}, retrieved {meta['retrieved_utc']})")
            return 0

    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if key:
        rows, url = from_api(a.vintage, key)
        method = "Census Data API"
    else:
        print("CENSUS_API_KEY not set: using the ACS table-based summary file (same published estimates)")
        rows, url = from_summary_file(a.vintage)
        method = "ACS table-based summary file"
    tracts = [r for r in rows if len(r["GEOID"]) == 11]
    if not tracts:
        print("ERROR: no Harris County tracts returned", file=sys.stderr)
        return 1

    RAW.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: r["GEOID"])
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["GEOID", *VARS])
        w.writeheader()
        w.writerows(rows)
    retrieved = dl.now_utc()
    meta = {"table": TABLE, "table_title": "Tenure (occupied housing units)", "vintage": a.vintage,
            "dataset": f"ACS {a.vintage - 4}-{a.vintage} 5-year", "geography": "2020 census tracts, Harris County, TX",
            "variables": VARS, "method": method, "url": url, "retrieved_utc": retrieved,
            "tracts": len(tracts), "newest_vintage_seen": newest}
    META.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")

    manifest = dl.load_manifest()
    manifest[("acs", OUT.name)] = {
        "dataset": "acs", "file": OUT.name, "url": url, "downloaded_utc": retrieved,
        "bytes": OUT.stat().st_size, "sha256": dl.sha256(OUT), "server_last_modified": "",
        "note": f"{meta['dataset']} table {TABLE}, {len(tracts)} tracts + county row; via {method}"}
    dl.save_manifest(manifest)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(tracts)} tracts ({meta['dataset']}, {method})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
