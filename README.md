# Hidden Flood Risk Outside the Floodplain

**A parcel-level, open web map for home buyers in Harris County, Texas**

This repository holds the research code for a peer-reviewed GIS paper. The paper asks:

1. How many residential parcels in Harris County lie **outside** the FEMA 100-year floodplain (SFHA) but in census
   tracts with a significant NFIP claims history or a high FEMA National Risk Index flood rating ("hidden-risk"
   parcels)?
2. Can this risk be delivered to home buyers through a fast, explainable, open web map?

Only public data is used. See [DATA_SOURCES.md](DATA_SOURCES.md).

> **Status:** Phases 1–6 are done (download, prepare, FEMA-zone classification, tract risk join, core analysis, sensitivity). Results are
> **provisional** until they are re-run with the official FEMA NFHL (see below). Later phases are placeholders.

## Requirements
- Python 3.11. Exact versions are in `requirements.txt` (direct dependencies) and `requirements.lock` (all dependencies).
- About 8 GB of free disk space.
- Phase 8 only: [tippecanoe](https://github.com/felt/tippecanoe), which runs on Linux or macOS. It has no Windows build, so on
  Windows use the provided GitHub Actions workflow, or WSL2.

## Reproduce
```bash
# 1. environment (uv shown; plain venv + pip works too)
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.lock      # Windows: .venv\Scripts\python.exe
# 2. pipeline (Linux/macOS with GNU make)
make download           # Phase 1: about 1.3 GB of raw data, plus the inventory
make prepare            # Phase 2: layers in EPSG:3081, written to data/interim/ (about 4 min)
make classify           # Phase 3: FEMA zone class per parcel (about 1.5 min)
```

On Windows, where `make` isn't installed, use `tasks.py`, which runs the same steps:
```powershell
.venv\Scripts\python.exe tasks.py download --nfhl-fallback esri
.venv\Scripts\python.exe tasks.py prepare
.venv\Scripts\python.exe tasks.py classify
```

| Step | Writes | Report |
|---|---|---|
| download | `data/raw/`, `data/download_manifest.csv` (checksums and dates) | `outputs/notes/phase1_inventory.md` |
| prepare | `data/interim/*.parquet` | `outputs/notes/phase2_prepare.md` |
| classify | `data/processed/parcel_fema.parquet` | `outputs/notes/phase3_classify.md`, `outputs/tables/phase3_*.csv` |

Re-running `download` skips files whose checksum already matches the manifest.

### If the FEMA flood map host is unreachable
`msc.fema.gov` may refuse connections from some networks outside the US. You can either:
- run the **Fetch official FEMA NFHL** workflow (Actions tab) and copy the artifact's `NFHL_48201C.zip` into
  `data/raw/nfhl/`, then run `python src/01_download.py --only nfhl` to record it in the manifest. Then rebuild
  the flood layer and the classes with `python src/02_prepare.py --only nfhl` followed by `python tasks.py classify`, or
- for development only, run `python src/01_download.py --nfhl-fallback esri`, which uses a redistribution of the NFHL
  by Esri (see DATA_SOURCES.md). Do not use this for published results.

## Deployment plan (Phase 8)
- **Website** (`web/`): GitHub Pages, deployed by GitHub Actions. The workflow also builds the tiles, because tippecanoe needs Linux.
- **Vector tiles** (`.pmtiles`, too large for GitHub's 100 MB file limit): Cloudflare R2, read through HTTP range requests.
  The tile URL is a single setting in `web/app.js`, so it can point to another host if needed.
- **Archive**: a Zenodo release of the code, the result tables and the PMTiles file, giving a citable DOI.

## Repository layout
```
data/raw/ interim/ processed/   data (git-ignored); data/download_manifest.csv is tracked
src/01_download.py              Phase 1: downloads with checksums
src/01_inspect_raw.py           Phase 1: inventory of the raw data
src/02_prepare.py ... 09_*.py   Phases 2-9
src/08_tiles.sh                 Phase 8: vector tiles (tippecanoe -> PMTiles)
web/                            static MapLibre GL JS site
outputs/figures tables notes    paper outputs
```

## License
The code is released under the MIT license (see [LICENSE](LICENSE)). The data remains under its publishers' terms (see DATA_SOURCES.md).
This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal
Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved
from the Agency's website(s).
