# Hidden Flood Risk Outside the Floodplain

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25237213.svg)](https://doi.org/10.5281/zenodo.25237213)

**Out-of-time validation, the insurance effect and an open parcel web map for Harris County, Texas**

Paper: *Hidden Flood Risk Outside the Floodplain: Out-of-Time Validation, the Insurance Effect and an Open Parcel Web Map for Harris County, Texas* (in preparation).

This repository holds the research code for a peer-reviewed GIS paper. The paper asks:

1. How many residential parcels in Harris County lie **outside** the FEMA 100-year floodplain (SFHA) but in census
   tracts with a heavy NFIP claims history ("hidden-risk" parcels)? FEMA's National Risk Index flood rating is
   shown for information and tested as a sensitivity variant, but is not part of the definition (since December
   2026).
2. Can this risk be delivered to home buyers through a fast, explainable, open web map?

Only public data is used. See [DATA_SOURCES.md](DATA_SOURCES.md).

**Author:** Shahbaz Ali Syed (Independent Researcher) ·
ORCID [0009-0003-4559-691X](https://orcid.org/0009-0003-4559-691X) ·
contact via [GitHub](https://github.com/shahbazsyed128)

**Version:** 1.1.0 (see [CHANGELOG.md](CHANGELOG.md)). The web map shows its version and build ID (git commit) in
*About the data*.

> **Status:** all 10 phases are done: download, preparation, flood-zone classification, risk join, analysis,
> sensitivity, figures, web map, an optional model estimate and the write-up, all using the official FEMA NFHL for
> Harris County (NFHL_48201C). Live map: https://shahbazsyed128.github.io/harris-hidden-flood-risk/ .
> Method and limitations: [outputs/notes/methods.md](outputs/notes/methods.md),
> [outputs/notes/limitations.md](outputs/notes/limitations.md).

## Requirements
- Python 3.11. Exact versions are in `requirements.txt` (direct dependencies) and `requirements.lock` (all dependencies).
- About 8 GB of free disk space.
- Phase 8 only: [tippecanoe](https://github.com/felt/tippecanoe), which runs on Linux or macOS. It has no Windows build, so on
  Windows use the provided GitHub Actions workflow, or WSL2.

## Reproduce from scratch
```bash
# 0. get the code
git clone https://github.com/shahbazsyed128/harris-hidden-flood-risk.git
cd harris-hidden-flood-risk
# 1. environment (uv shown; plain venv + pip works too)
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.lock      # Windows: .venv\Scripts\python.exe
source .venv/bin/activate                                           # Windows: .venv\Scripts\activate
# 2. everything for the paper (Phases 1-7 and 10), Linux/macOS with GNU make
make all
# or step by step:
make download           # Phase 1: about 1.3 GB of raw data, plus the inventory
make prepare            # Phase 2: layers in EPSG:3081, written to data/interim/ (about 4 min)
make classify           # Phase 3: FEMA zone class per parcel (about 1.5 min)
make join               # Phase 4: claims and NRI per 2020 tract, joined to parcels
make analyze            # Phases 5-6: headline results, 21 sensitivity variants, 12-run sensitivity grid,
                        #   Hurricane Harvey validation, renter exposure
make figures            # Phase 7: Figures 1-5 and Tables 1-4 (300 dpi PNG + SVG)
make facts              # Phase 10: FEMA map panel dates and other facts for the write-up
# 3. optional model estimate (Phase 9): about 260 MB more data, about 16 min
make ml
# 4. web map data (Phase 8); tiles need tippecanoe (Linux/macOS), see "Web map" below
make webdata
make tiles
make serve              # preview at http://localhost:8000
```

On Windows, where `make` isn't installed, use `tasks.py`, which runs the same steps
(`python tasks.py all`, `python tasks.py ml`, `python tasks.py webdata`, ...):
```powershell
.venv\Scripts\python.exe tasks.py all
.venv\Scripts\python.exe tasks.py ml
```

| Step | Writes | Report |
|---|---|---|
| download | `data/raw/`, `data/download_manifest.csv` (checksums and dates) | `outputs/notes/phase1_inventory.md` |
| prepare | `data/interim/*.parquet` | `outputs/notes/phase2_prepare.md` |
| classify | `data/processed/parcel_fema.parquet` | `outputs/notes/phase3_classify.md`, `outputs/tables/phase3_*.csv` |
| join | `data/processed/parcels_risk.parquet`, `tracts_risk.parquet` | `outputs/notes/phase4_join_risk.md` |
| analyze | `data/processed/parcels_hidden.parquet`, `outputs/key_findings.json`, `data/derived/renter_*` | `outputs/notes/phase5_summary.md`, `phase6_sensitivity.md`, `outputs/tables/sensitivity.md` (grid), `validation.md` (Harvey), `renter_exposure.md` |
| figures | `outputs/figures/fig*.png/.svg`, `outputs/tables/table*.csv/.md` | `outputs/figures/captions.md` |
| ml (optional) | `data/processed/ml_tracts.parquet`, `data/derived/ml_estimate.csv`, `outputs/tables/phase9_*`, `outputs/figures/phase9_*` | `outputs/notes/phase9_ml.md` |
| facts | `outputs/tables/phase10_*` | used by `outputs/notes/limitations.md` |
| webdata, tiles | `web/data/` (tracts.json, meta.json, flood.pmtiles) | `outputs/notes/phase8_web.md` |

The full run needs about 8 GB of free disk. All random steps use fixed seeds, so the same raw files (checked
against the SHA-256 values in `data/download_manifest.csv`) and the pinned packages should give the same tables.
`methods.md` and `limitations.md` in `outputs/notes/` are written by hand from these outputs; every number in
them can be traced to a generated table or report.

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

### If parcel outlines cannot be redistributed (fallback, not enabled)

The parcel outlines come from the Harris Central Appraisal District (HCAD). HCAD has confirmed that this use of its
parcel data is permissible, so this fallback is not needed; it is kept for anyone reusing the code with other parcel
data. If parcel geometry could not be redistributed in the web map, the map can be rebuilt without it. The analysis, tables and figures do not
change; only the web layer does. Set `PARCEL_GEOMETRY` for the export step:

| Value | Web map shows |
|---|---|
| `polygons` (default) | parcel outlines, as now |
| `points` | one interior point per parcel (circles), with the same attributes and popups; no outlines |
| `none` | no parcel layer; tracts only (claims density and trigger), with the tract layer on by default |

```
PARCEL_GEOMETRY=points python src/08_export.py && bash src/08_tiles.sh
```

The choice is recorded in `web/data/meta.json` (`parcel_geometry`), and the map reads it. The default build is
unchanged until the variable is set.

### Key findings panel
`src/05_analysis.py` writes [`outputs/key_findings.json`](outputs/key_findings.json): residential parcels, parcels
in the SFHA, parcels in the 500-year zone, hidden-risk parcels (count and % of residential parcels outside the
SFHA), the share of NFIP claims in tracts where more than 50% of residential parcels are outside the SFHA, and the
number of tracts meeting the claims threshold (and, for information, rated NRI *Very High*). Each entry carries a `how` field that states its
computation, and the file records the rule, version and build ID. `src/08_export.py` copies the file to
`web/data/key_findings.json`, and the map's *Key findings* panel renders it. No numbers are typed into the page,
so the panel always matches the build. If the file is missing, the panel stays hidden.

### Hurricane Harvey validation

`src/06_validation_harvey.py` asks whether the flag would have pointed to the right places before Harvey. It rebuilds
the claims trigger from NFIP claims with `yearOfLoss` before 2017 only (same P75 rule, threshold recomputed), on the
housing stock as of 2017 (residential parcels with HCAD `yr_impr` <= 2017), then counts the claims tagged
`floodEvent == "Hurricane Harvey"` (48,993 in Harris County) per 1,000 of those residential parcels.
Claims are grouped by `floodZoneCurrent` (A/V zones: inside the SFHA; B/C/X: outside) and by their 2020 tract.
Intervals come from a cluster bootstrap over tracts (2,000 resamples, seed 20170825). Main result: 58.0 Harvey claims
per 1,000 parcels in the pre-Harvey hidden-risk group vs 17.6 outside the SFHA without the flag, a ratio of 3.30
(95% interval 2.63-4.13); 289.6 inside the SFHA. Robustness variants (rated zone, residential claims only, P66.7 and
P90 thresholds, NRI added, tracts mapped on pre-Harvey panels, today's parcels, older claims only) give ratios of
2.55-3.72; on today's parcels, including homes improved after 2017, the ratio is 3.72 (2.91-4.72).

A second, claims-independent check uses the observed flood extent of Copernicus EMS activation EMSR229 (radar
imagery of 28 August 2017). It does not support the flag: hidden-risk parcels were less often inside the mapped
flood than other parcels outside the SFHA. But the layer is a weak test of it. At 100 m, radar misses most flooding
between buildings; only 1.5% of residential parcels fall inside the extent; and 90.6% of those have an HCAD year
improved (`yr_impr`) after 2017, mostly in far west Harris County. That land had little claims history and was
mostly built on after Harvey. Among parcels improved by 2017 the comparison is inconclusive.

Two USGS sources give a check based on water levels on the ground, again without claims. The USGS Harvey inundation
polygon for the San Jacinto basin (doi:10.5066/F7VH5N3N) was built from surveyed high-water marks on a terrain
model. It covers north Harris only: 257,199 residential parcels in 152 tracts, 17 of them flagged. Inside its mapped
boundary, 190.4 per 1,000 hidden-risk parcels were inside the flood polygon vs 99.3 per 1,000 other parcels outside
the SFHA, a ratio of 1.92 (95% interval 0.92-3.49: consistent in direction but inconclusive; 2.01 among parcels improved by 2017). County-wide,
hidden-risk parcels were within 250 m of one of the 586 USGS Harvey high-water marks 3.58 times as often (1.85-6.07;
500 m: 2.82). High-water marks are not a random sample of flooded places, so this shows nearness to recorded flooding, not
flooding. Design, all variants and weaknesses are in [outputs/notes/validation.md](outputs/notes/validation.md); Figure 4 and
[Table 3](outputs/tables/table3_validation.md) show them.

### Claims per insured home (NFIP policies, optional)

`make policies` (or `python tasks.py policies`) downloads the OpenFEMA NFIP Redacted Policies v3 file (2.5 GB) and
runs `src/06_policies.py`. Only insured homes can file claims, so a tract can score high because it floods often or
because many of its homes are insured. Outside the SFHA, flagged tracts had 282 residential policies in force per
1,000 parcels at Harvey's landfall, other tracts 160: 1.8 times the take-up. Per insured home, flagged areas still
filed 1.92 times as many Harvey claims (95% interval 1.53-2.37), against 3.30 per parcel. So about half of the
per-parcel signal is insurance, and flagged areas also flooded more per insured home. An insurance-adjusted trigger
(claims per policy-year, 2010-2016) gives 1.79. Details: [outputs/notes/policies.md](outputs/notes/policies.md).

### Buyouts (HCFCD, optional)

`make buyouts` (or `python tasks.py buyouts`) downloads the buyout lots from the Harris County Flood Control
District's right-of-way layer (4,559 lots, `PROGRAM` LIKE 'BUYOUT%'; only the account, program, deed date and lot
outline are requested) and runs `src/06_buyouts.py`. Bought-out lots barely touch the results: 4,459 of them are now
exempt (HCAD state class X1) and so are not residential parcels. Only 21 residential parcels match a lot (20 in the
SFHA, 1 hidden risk). Without them the main rule flags 164,102 parcels instead of 164,103, with the same threshold
and triggered tracts. Adding the 1,238 lots bought out after Harvey back to the Harvey denominators moves the
hidden / neither ratio from 3.718 to 3.717. The layer is used only to identify lots and is not redistributed (HCFCD
states no licence). Details: [outputs/notes/buyouts.md](outputs/notes/buyouts.md).

### Renter exposure (extension)
Who lives in hidden-risk tracts: renter vs owner households, from ACS 2020-2024 5-year table B25003 (Tenure).
The hidden-risk definition and every earlier output are unchanged.

- `python tasks.py acs` (`src/01_download_acs.py`) pulls B25003 for the 1,115 Harris County 2020 tracts into
  `data/raw/acs_b25003.csv`, using the Census Data API when `CENSUS_API_KEY` is set and otherwise the Census Bureau's
  table-based summary file (same estimates). See DATA_SOURCES.md, item 6.
- `python tasks.py renters` (`src/06_renter_exposure.py`) computes, per tract, the renter share of households with its
  90% margin of error (Census proportion formula) and flags estimates with a coefficient of variation over 30% as low
  reliability. A **hidden-risk tract** is a 2020 tract containing at least one hidden-risk residential parcel; a
  stricter "majority" version (>= 50% of residential parcels hidden risk) is reported alongside. For the main
  definition and all 18 sensitivity variants it writes the renter and owner households in hidden-risk tracts, the
  share of all county renters and owners living there, and their ratio:
  [`data/derived/renter_exposure.json`](data/derived/renter_exposure.json),
  [`data/derived/renter_tracts.csv`](data/derived/renter_tracts.csv),
  [Table 4](outputs/tables/table4_renter_exposure.md) and the note
  [`outputs/notes/renter_exposure.md`](outputs/notes/renter_exposure.md).
- `src/07_figures_renters.py` draws Figure 5 (`outputs/figures/fig5_renter_share_hidden.*`).
- Result (main definition): 21.9% (±0.4) of the county's
  renter households live in the 243 hidden-risk tracts, vs 19.5%
  (±0.3) of owner households (ratio 1.13). Renters are therefore slightly
  over-represented under the main definition; across the variants the ratio runs from
  0.62 to 1.54.
- The results are tract-level (ecological): they show where renter households live, not the flood risk of any
  individual renter or home.
- Web map: the layer *Renters in hidden-risk tracts* (off by default) colours hidden-risk tracts by renter share and
  hatches low-reliability estimates. Popups show renter households (± MOE) and renter share, and the *Key findings*
  panel adds the renter headline from `web/data/renter_exposure.json`. The layer reads `tracts.json` and matches
  tracts by GEOID, so the vector tiles are unchanged.

### Keyboard use
Tab to the map, then use the arrow keys to pan and + / − to zoom. Press Enter for the details of the place under the
centre cross, and Escape to close them. A search result chosen with Enter opens the details for that address.

### Layout check
With the preview server running, `node src/08_check_layout.mjs http://localhost:8765/` checks Chromium, Firefox and
WebKit. It sweeps widths from 320 to 2560 px with header text at 100%, 130% and 150%, using a wide font to stand
in for enlarged text. It also tests the reference widths 360, 768, 1366, 1920 and 2560 px with tab order and
keyboard opening of the About dialog. The report goes to `outputs/notes/layout_check.md`, and the script exits
non-zero on any failure. Install Playwright first:
`npm install --no-save playwright@1 && npx playwright install chromium firefox webkit`.

### Performance and accessibility
`outputs/notes/performance.md` gathers the tile file size, first-load and street-level measurements (desktop, and a
phone profile throttled to "Slow 4G" with a 4x slower CPU), and the accessibility checks. To repeat them:
`node src/08_measure.mjs <site-url> perf.json 3`, the same with `PROFILE=mobile`, and
`node src/08_check_a11y.mjs <site-url> outputs/notes/a11y_check.md`. The last runs axe-core (WCAG 2.x A/AA rules)
in six map states, walks the page with the keyboard and computes legend colour contrast; it needs
`npm install --no-save axe-core@4` next to Playwright.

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

**Input check.** Some sources are published at undated URLs (HCAD's account table, the OpenFEMA claims file), so a
fresh download can bring a newer file and shift a few counts. After the downloads, the build runs
`src/01_verify_inputs.py`, which compares every raw file with the checksums in the committed
`data/download_manifest.csv` and **stops the build** if one differs, naming the file. To publish with the newer file
anyway, tick *allow changed inputs* when starting the run (the map's numbers may then differ from the paper); to
adopt it properly, download it locally (`python src/01_download.py --only <dataset> --force`), rerun the pipeline,
update the paper and commit the new manifest. The build downloads afresh only when its cache is empty (after a
change to `src/01_download.py`, or when GitHub drops a cache unused for 7 days).

Zenodo: sign in to Zenodo with GitHub, switch this repository on under *GitHub* in Zenodo, then publish a GitHub
release. Attach `flood.pmtiles` (from the workflow's `build-outputs` artifact) to the Zenodo record.

## Model estimate (Phase 9, optional)
`src/09_ml_optional.py` tests whether public data can tell which tracts have a high flood-claims history (the
claims trigger of the hidden-risk rule). It computes tract predictors from USGS 3DEP elevation, USGS NHD streams
and NLCD 2021 impervious surface (downloaded by `python src/01_download.py --only dem nhd nlcd`), adds the FEMA
map shares and optionally the NRI scores, and fits a random forest and a logistic regression. Validation is
spatial: whole clusters of neighbouring tracts are held out. Held-out AUC (spatial CV, random forest): 0.762 with
terrain, streams, impervious and FEMA map; 0.677 without the FEMA map; the SFHA share alone scores 0.757. Details:
[outputs/notes/phase9_ml.md](outputs/notes/phase9_ml.md).

`src/09_ml_harvey.py` gives the model the flag's Harvey test: trained on the pre-2017 claims trigger, its top quarter
of tracts had 1.63 times as many Harvey claims per home outside the SFHA as the other tracts (95% CI 1.20-2.24),
against 3.30 for the pre-2017 claims flag. Details: [outputs/notes/phase9_ml_harvey.md](outputs/notes/phase9_ml_harvey.md).

`src/09_capture_curve.py` compares ranking scores on the same test: tracts are added from the highest score down and
the cumulative share of Harvey claims outside the SFHA is traced against the share of parcels outside it. At the
flag's 16.1% of parcels, pre-2017 claims capture 39.0% of those claims (95% CI 33.6-44.6); the 500-year-zone share,
stream distance, NRI score and model estimate capture 13.6-29.8%. Details:
[outputs/notes/capture_curve.md](outputs/notes/capture_curve.md).

The web map shows the out-of-fold estimate as **Model estimate (experimental)**, off by default and labelled as an
estimate, not an official determination. The estimates are committed in `data/derived/ml_estimate.csv`, so the
web build does not re-run the model.

## Repository layout
```
data/raw/ interim/ processed/   data (git-ignored); data/download_manifest.csv is tracked
data/derived/                   small derived results that are tracked (renter extension, model estimate)
src/01_download.py              Phase 1: downloads with checksums
src/01_inspect_raw.py           Phase 1: inventory of the raw data
src/01_download_acs.py          renter extension: ACS B25003 tenure for Harris tracts
src/01_verify_inputs.py         Phase 1: checks raw files against the committed manifest checksums (used by the site build)
src/06_buyouts.py               HCFCD buyout lots among the parcels; results without them (optional)
src/06_policies.py              claims per insured home: NFIP policies, take-up, Harvey claims per policy (optional)
src/06_validation_harvey.py     Hurricane Harvey validation: pre-2017 trigger vs Harvey claims (Figure 4, Table 3)
src/06_renter_exposure.py       renter extension: renter vs owner households in hidden-risk tracts
src/07_figures_renters.py       renter extension: Figure 5
src/02_prepare.py ... 09_*.py   Phases 2-9
src/09_ml_optional.py           Phase 9: tract model estimate (spatial CV, AUC, permutation importance)
src/09_ml_harvey.py             Phase 9: Harvey test of the model estimate (trained on pre-2017 claims)
src/09_capture_curve.py         Harvey capture curves: the flag's score vs simple ranking baselines
src/10_facts.py                 Phase 10: facts for the write-up (FEMA map panel dates, claims years)
src/08_export.py                Phase 8: web data (FlatGeobuf, tracts.json, meta.json)
src/08_tiles.sh                 Phase 8: vector tiles (tippecanoe -> PMTiles)
src/08_tile_stats.py            Phase 8: tile sizes per zoom and features dropped (PMTiles reader)
src/08_measure.mjs              Phase 8: load-time and tile-request measurement (Playwright, 5 runs)
src/08_check_layout.mjs         header layout check: 3 engines, 320-2560 px, text at 100/130/150% (Playwright)
src/08_check_a11y.mjs           accessibility check: axe-core in 6 states, keyboard walk, legend contrast (Playwright)
src/serve.py                    local preview server with HTTP range support
web/                            static MapLibre GL JS site
outputs/figures tables notes    paper outputs; outputs/notes/methods.md and limitations.md are the write-up
```

## How to cite
Cite the version and build you used. The web map's *About the data* dialog shows both, with copy buttons.
GitHub's *Cite this repository* button reads [CITATION.cff](CITATION.cff).

**Web map**
> Syed, S. A. (2026). *Hidden flood risk outside the floodplain: Harris County, Texas* [Web map]. Version 1.1.0,
> build `<commit>`. https://shahbazsyed128.github.io/harris-hidden-flood-risk/

**Code**
> Syed, S. A. (2026). *harris-hidden-flood-risk* (Version 1.1.0) [Computer software]. Zenodo.
> https://doi.org/10.5281/zenodo.25237213

Archived on Zenodo. **DOI for all versions: [10.5281/zenodo.25237213](https://doi.org/10.5281/zenodo.25237213)** (always resolves to the latest release).
Version-specific DOI for v1.0.1: [10.5281/zenodo.25237919](https://doi.org/10.5281/zenodo.25237919). Each GitHub release creates a new version DOI
under the same all-versions DOI. `.zenodo.json` holds the archive metadata.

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
