# Hidden Flood Risk Outside the Floodplain

**A parcel-level, open web map for home buyers in Harris County, Texas**

This repository holds the research code for a peer-reviewed GIS paper. The paper asks:

1. How many residential parcels in Harris County lie **outside** the FEMA 100-year floodplain (SFHA) but in census
   tracts with a significant NFIP claims history or a high FEMA National Risk Index flood rating ("hidden-risk"
   parcels)?
2. Can this risk be delivered to home buyers through a fast, explainable, open web map?

Only public data is used. See [DATA_SOURCES.md](DATA_SOURCES.md).

**Author:** Shahbaz Ali Syed (Independent Researcher) ·
ORCID [0009-0003-4559-691X](https://orcid.org/0009-0003-4559-691X) ·
contact via [GitHub](https://github.com/shahbazsyed128)

**Version:** 1.0.0 (see [CHANGELOG.md](CHANGELOG.md)). The web map shows its version and build ID (git commit) in
*About the data*.

> **Status:** Phases 1–8 are done (download, prepare, classification, risk join, analysis, sensitivity, figures, web map),
> using the official FEMA NFHL for Harris County (NFHL_48201C). Live map:
> https://shahbazsyed128.github.io/harris-hidden-flood-risk/ . Phases 9 (optional ML) and 10 (write-up) are next.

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

## Web map (Phase 8)
`python tasks.py webdata` writes `web/data/tracts.json`, `web/data/meta.json` and the FlatGeobuf inputs for the tiles
(`data/processed/web/`). The tiles themselves (`web/data/flood.pmtiles`) need tippecanoe, so they are built by the
**Build data, tiles and site** workflow on Linux (or `make tiles` on Linux/macOS).

To preview locally (works before R2 and Pages are set up):
1. Actions → **Build data, tiles and site** → *Run workflow* (about 30–60 min). Without the R2 settings it skips the
   upload and deploy steps but still builds the tiles.
2. On the finished run's page, download the **web-data** artifact and unzip it into `web/data/` (it holds
   `flood.pmtiles`, `tracts.json` and `meta.json`).
3. Run `python tasks.py serve` and open http://localhost:8000. This server supports the HTTP range requests that
   PMTiles needs; Python's built-in `http.server` does not.

Hosting:
- **Website** (`web/`): GitHub Pages, deployed by the workflow.
- **Vector tiles** (`flood.pmtiles`): Cloudflare R2, read with HTTP range requests. The workflow writes the R2 URL
  into `web/config.js`. While the file is under GitHub Pages' 100 MB file limit, a backup copy is also published
  with the site; the map switches to it when the R2 host cannot be reached (some networks block it).
- **Archive**: a Zenodo release of the code, the result tables and the PMTiles file, giving a citable DOI.

### Key findings panel
`src/05_analysis.py` writes [`outputs/key_findings.json`](outputs/key_findings.json): residential parcels, parcels
in the SFHA, parcels in the 500-year zone, hidden-risk parcels (count and % of residential parcels outside the
SFHA), the share of NFIP claims in tracts where more than 50% of residential parcels are outside the SFHA, and the
number of tracts meeting the claims and NRI thresholds. Each entry carries a `how` field that states its
computation, and the file records the rule, version and build ID. `src/08_export.py` copies the file to
`web/data/key_findings.json`, and the map's *Key findings* panel renders it. No numbers are typed into the page,
so the panel always matches the build. If the file is missing, the panel stays hidden.

### Layout check
With the preview server running, `node src/08_check_layout.mjs http://localhost:8765/` checks Chromium, Firefox and
WebKit. It sweeps widths from 320 to 2560 px with header text at 100%, 130% and 150%, using a wide font to stand
in for enlarged text. It also tests the reference widths 360, 768, 1366, 1920 and 2560 px with tab order and
keyboard opening of the About dialog. The report goes to `outputs/notes/layout_check.md`, and the script exits
non-zero on any failure. Install Playwright first:
`npm install --no-save playwright@1 && npx playwright install chromium firefox webkit`.

### Deploying the web map
One-time setup (repository owner):
1. **R2 bucket.** In the Cloudflare dashboard, open R2, create a bucket (for example `harris-flood-tiles`), and under
   *Settings → Public access* enable the `r2.dev` subdomain (or connect a custom domain). Note the public URL,
   for example `https://pub-xxxx.r2.dev`.
2. **CORS.** In the bucket's *Settings → CORS policy*, add:
   ```json
   [{"AllowedOrigins": ["https://shahbazsyed128.github.io", "http://localhost:8000"],
     "AllowedMethods": ["GET", "HEAD"],
     "AllowedHeaders": ["range", "if-match"],
     "ExposeHeaders": ["ETag"],
     "MaxAgeSeconds": 3600}]
   ```
3. **API token.** R2 → *Manage API tokens* → create a token with *Object Read & Write* on this bucket only. Copy the
   access key ID and secret (shown once) and your Cloudflare account ID.
4. **GitHub settings** (repository → Settings → Secrets and variables → Actions):
   - secrets: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`
   - variables: `R2_BUCKET` (bucket name), `R2_PUBLIC_URL` (public URL, no trailing slash)
5. **Pages.** Settings → Pages → Source: *GitHub Actions*.

Each deployment: Actions → **Build data, tiles and site** → *Run workflow* (tick *measure* to record load time and tile
requests in the run summary). The tiles are uploaded under `v/<commit>/flood.pmtiles`, so old versions stay
available and a new build never breaks a page that is already open.

Zenodo: sign in to Zenodo with GitHub, switch this repository on under *GitHub* in Zenodo, then publish a GitHub
release. Attach `flood.pmtiles` (from the workflow's `build-outputs` artifact) to the Zenodo record.

## Repository layout
```
data/raw/ interim/ processed/   data (git-ignored); data/download_manifest.csv is tracked
src/01_download.py              Phase 1: downloads with checksums
src/01_inspect_raw.py           Phase 1: inventory of the raw data
src/02_prepare.py ... 09_*.py   Phases 2-9
src/08_export.py                Phase 8: web data (FlatGeobuf, tracts.json, meta.json)
src/08_tiles.sh                 Phase 8: vector tiles (tippecanoe -> PMTiles)
src/08_tile_stats.py            Phase 8: tile sizes per zoom and features dropped (PMTiles reader)
src/08_measure.mjs              Phase 8: load-time and tile-request measurement (Playwright, 5 runs)
src/08_check_layout.mjs         header layout check: 3 engines, 320-2560 px, text at 100/130/150% (Playwright)
src/serve.py                    local preview server with HTTP range support
web/                            static MapLibre GL JS site
outputs/figures tables notes    paper outputs
```

## How to cite
Cite the version and build you used. The web map's *About the data* dialog shows both, with copy buttons.
GitHub's *Cite this repository* button reads [CITATION.cff](CITATION.cff).

**Web map**
> Syed, S. A. (2026). *Hidden flood risk outside the floodplain: Harris County, Texas* [Web map]. Version 1.0.0,
> build `<commit>`. https://shahbazsyed128.github.io/harris-hidden-flood-risk/

**Code**
> Syed, S. A. (2026). *harris-hidden-flood-risk* (Version 1.0.0) [Computer software].
> https://github.com/shahbazsyed128/harris-hidden-flood-risk

A Zenodo DOI will be added here when v1.0.0 is released. `.zenodo.json` holds the archive metadata.

## Versioning
- The version number is in [`VERSION`](VERSION) (Semantic Versioning). `src/08_export.py` copies it into
  `web/data/meta.json` together with the short git commit (the *build ID*) and the build time.
- Changes are listed in [CHANGELOG.md](CHANGELOG.md).
- A release means a git tag `vX.Y.Z` followed by a GitHub release, which Zenodo archives with a DOI. Before
  tagging, update `VERSION`, `CITATION.cff` (`version`, `date-released`), `.zenodo.json` (`version`) and the changelog.

## License and data attribution
- **Code:** MIT license (see [LICENSE](LICENSE)), © 2026 Shahbaz Ali Syed.
- **Data:** not covered by the MIT license. Each dataset stays under its publisher's terms. Required credit lines
  are in [DATA_SOURCES.md](DATA_SOURCES.md#required-attribution). In short: parcels from the Harris Central Appraisal
  District (HCAD); flood zones, National Risk Index and NFIP claims from FEMA; census tracts from the U.S. Census
  Bureau; basemap © OpenMapTiles and © OpenStreetMap contributors.
- This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal
  Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved
  from the Agency's website(s).
