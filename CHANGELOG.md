# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).
The version number lives in [`VERSION`](VERSION). The build writes it into `web/data/meta.json`, and the web map
shows it next to the build ID (git commit).

## [Unreleased]

### Added
- Harvey capture curves (`src/09_capture_curve.py`): tracts ranked by the flag's own score (pre-2017 claims per
  1,000 parcels) and by four baselines (500-year-zone share, distance to the nearest stream, NRI flood score, the
  out-of-fold model estimate). At the flag's 16.1% of parcels outside the SFHA the claims score captures 39.0%
  (33.6-44.6) of outside-SFHA Harvey claims, the best baseline 29.8% (500-year zone); paired intervals of every
  difference exclude zero. `src/09_ml_harvey.py` now saves its out-of-fold estimates for this.
- Harvey test robustness rows: today's parcels (3.72, 2.91-4.72), today's parcels in the rates only (3.56),
  parcels of unknown year kept (3.30), and triggers built from claims before 2015 (3.01) or 2010 (3.02).

### Changed
- Web map page title now matches the paper title.
- Harvey test rebased on the housing stock as of 2017: the pre-2017 trigger and every rate denominator use the
  1,043,497 residential parcels with HCAD `yr_impr` <= 2017 (unknown year dropped). Primary ratio 3.30 (2.63-4.13;
  threshold 146.4, 253 tracts); the earlier primary on today's parcels (3.72) is a robustness row. Dependent
  analyses rerun on the same stock: insurance per insured home 1.92 (1.53-2.37), model Harvey test 1.63, capture
  curves, buyouts. The USGS inundation-polygon ratio is now 1.92 (0.92-3.49), an interval that includes 1.
  Paper title: *Hidden Flood Risk Outside the Floodplain: Out-of-Time Validation, the Insurance Effect and an Open
  Parcel Web Map for Harris County, Texas* (README, CITATION.cff, .zenodo.json, site About).
- Main hidden-risk definition is now the claims trigger only (outside the SFHA AND tract claims per 1,000
  residential parcels >= P75 = 203.4). The NRI *Very High* trigger is no longer part of the flag: it barely
  separates high-claims tracts (AUC 0.566), would add 92,717 parcels on that evidence, lowers the Harvey ratio
  (3.14 vs 3.72) and cannot be rebuilt as of 2016. Hidden-risk parcels 256,821 -> 164,104 (15.1% of homes outside
  the SFHA); renter / owner ratio 0.96 -> 1.13. `HiddenRiskRule.use_nri` defaults to False; claims OR NRI variants
  are in `06_sensitivity.py` and the grid's NRI dimension is now none / OR *Very High*. Table of triggers rebuilt
  (main, parcels an NRI trigger would add, old definition).
- HCAD account table updated to HCAD's 13 December 2026 file (`Real_acct_owner.zip` and `Code_description_real.zip`
  are published at undated URLs and had been replaced; checksums in `data/download_manifest.csv`, version noted in
  DATA_SOURCES.md). A few state classes changed: 1,187,472 residential parcels (was 1,187,482), 97,258 in the SFHA,
  164,103 hidden-risk parcels (was 164,104). Everything rerun; tract-level results (claims threshold, 255 tracts,
  renters, Harvey ratios) unchanged. The Esri NFHL development copy (never used for published results) was deleted and removed from the manifest.
- Web map: the hidden-risk class is labeled "Elevated tract-level flood history (outside FEMA 100-year
  floodplain)" in the legend, popup and About text.
- Variant labels no longer carry revision history ("claims OR NRI Very High (alternative definition)").
- Web map: legend and popup describe the claims history only; the NRI rating is shown "for information, not part
  of the flag", and a new optional layer outlines NRI *Very High* tracts. `meta.json` records `nri_in_definition`.

## [1.1.0] - 2026-12-16
Claims per insured home, USGS Harvey checks and a buyout check. The headline results are unchanged.

### Added
- Buyouts: `src/06_buyouts.py` with the HCFCD buyout lots (new optional download `hcfcd_buyouts`, a paged ArcGIS
  query that requests only account, program, deed date and outline; Make/tasks target `buyouts`). Outputs
  `outputs/tables/buyouts.csv`, `outputs/notes/buyouts.md`, `outputs/buyouts_summary.json`. 21 residential parcels
  match a lot; without them 256,820 hidden-risk parcels (published 256,821), triggers unchanged; Harvey ratio with
  post-Harvey buyout lots added back 3.717 (published 3.718). `validation_summary.json` now lists the pre-2017
  triggered tracts. README, DATA_SOURCES (section 10, attribution), methods and limitations updated.
- USGS Harvey checks in `src/06_validation_harvey.py` (no claims used): parcels inside the USGS San Jacinto basin
  inundation polygon (doi:10.5066/F7VH5N3N) within its mapped boundary, and parcels within 250 m / 500 m of the 586
  USGS STN Harvey high-water marks in Harris County. New core download `usgs_harvey` (`San_Jacinto.zip`,
  `stn_hwms_harvey_harris.json`). Hidden-risk vs neither: 2.04 (1.02-3.82) inside the polygon; 3.90 (1.98-6.53)
  within 250 m of a mark. Table 3 gains panel C; README, DATA_SOURCES (section 9 and attribution), methods,
  limitations and the discussion draft updated. The Copernicus code now shares the new `parcel_rates` helper;
  its results are unchanged.
- Claims per insured home: `src/06_policies.py` with the OpenFEMA NFIP Redacted Policies v3 file (new optional download
  `nfip_policies`; Make/tasks target `policies`). Outputs `outputs/tables/policies.csv`, `outputs/notes/policies.md`,
  `outputs/policies_summary.json`. Flagged tracts outside the SFHA are about twice as insured (270 vs 137 residential
  policies per 1,000 parcels), and per insured home they still filed 1.95 times as many Harvey claims (1.56-2.41).
  `assign_claims` in `src/04_join_risk.py` gains an optional `summary_path` (default unchanged) so policies can reuse it.
- Zenodo DOI (all versions: 10.5281/zenodo.25237213; v1.0.1: 10.5281/zenodo.25237919) in the README badge and citation, `CITATION.cff` and the
  web map's About dialog.

## [1.0.1] - 2026-12-15
### Changed
- Hidden-risk colour darkened from #f47230 to #c94a10 (map, legend, favicon, Figures 1, 2 and 4), and the parcel
  fill opacity fixed at 0.85. The blue and orange parcels now have at least 3:1 contrast against the basemap as
  drawn (3.01:1 and 3.44:1; WCAG 1.4.11), the open issue from `outputs/notes/performance.md`.

## [1.0.0] - 2026-12-15
First release, archived on Zenodo. Everything below, from Phase 1 onward, is part of it.

### Added
- `outputs/key_findings.json`, written by `src/05_analysis.py`. It holds seven headline measures, each with a
  `how` field explaining its computation, plus the rule, version and build ID. `src/08_export.py` copies it to
  `web/data/`.
- A collapsible *Key findings* panel on the web map that reads the JSON, shows the hidden-risk definition,
  "How these numbers are computed" and a link to the method. It is open by default on screens at least
  1024×700 px and closed on smaller screens.
- The CI run summary and the `build-outputs` artifact include `key_findings.json`.

- Renter exposure extension: `src/01_download_acs.py` (ACS 2020-2024 5-year B25003 tenure, 2020 tracts; Census
  Data API with `CENSUS_API_KEY`, otherwise the Census Bureau's table-based summary file), `src/06_renter_exposure.py`
  (renter share with MOE and CV > 30% flag; renter and owner households in hidden-risk tracts for the main definition
  and all sensitivity variants; `data/derived/renter_exposure.json`, `data/derived/renter_tracts.csv`, Table 4) and
  `src/07_figures_renters.py` (Figure 5). Make/tasks targets `acs` and `renters`; the build workflow runs both.
  Main result: 26.4% of renter vs 27.5% of owner households
  live in hidden-risk tracts.
- Web map: layer *Renters in hidden-risk tracts* (off by default, low-reliability tracts hatched), renter rows in the
  popups, a renter headline in *Key findings*, ACS source and a "Why renters" paragraph in *About the data*.
  `meta.json` records the ACS vintage, table and retrieval date. The tiles are unchanged.
- `src/08_check_layout.mjs` and its report `outputs/notes/layout_check.md`: header layout check in three engines.
- Phase 9 (optional) model estimate: `src/09_ml_optional.py` (USGS 3DEP DEM, USGS NHD, NLCD 2021 impervious; random
  forest and logistic regression; spatial cross-validation; held-out AUC and permutation importance),
  `data/derived/ml_estimate.csv`, `outputs/notes/phase9_ml.md`, figures `phase9_ml_*`. Downloads with
  `python src/01_download.py --only dem nhd nlcd`; Make/tasks targets `mldata` and `ml`. rasterio 1.4.4 and
  scipy 1.17.1 pinned.
- Web map: layer *Model estimate (experimental)* (off by default, labelled as an estimate), with a popup row and
  the held-out AUC in the legend (`meta.json` → `ml`).
- Phase 10 write-up: `outputs/notes/methods.md`, `outputs/notes/limitations.md`, `src/10_facts.py`
  (FEMA map panel effective dates, claims years; Make/tasks target `facts`, also part of `all`), and a
  reproduce-from-scratch section in the README.

- Sensitivity grid (Task 7): `src/06_sensitivity_grid.py` crosses claims threshold (P66.7 / P75 / P90) x NRI threshold
  ('Very High' / 'Relatively High' and above) x SFHA assignment (interior point / >= 50% area overlap) = 12 runs. It
  writes `outputs/tables/sensitivity.csv` and `.md`, plus `outputs/sensitivity_summary.json`. For each run: counts, the
  change vs the main definition, the Jaccard agreement with it, and tracts meeting each trigger. The rows that change
  at most one choice are checked against `phase6_sensitivity.csv`, and the script stops if they differ. A
  sensitivity note in the About dialog reads its numbers from the JSON. It runs in `make analyze`, `tasks.py analyze`
  and the build workflow, which now also runs `06_sensitivity.py`.
- Hurricane Harvey validation (Task 8): `src/06_validation_harvey.py` rebuilds the claims trigger from claims with
  `yearOfLoss` < 2017 and counts the 48,993 claims tagged `floodEvent == "Hurricane Harvey"` per 1,000 residential
  parcels, grouped by `floodZoneCurrent` and 2020 tract (the Phase 4 crosswalk, reused unchanged). Cluster bootstrap
  over tracts (2,000 resamples). Result: 55.8 vs 15.0 per 1,000 outside the SFHA with vs without the pre-Harvey flag,
  ratio 3.72 (95% interval 2.95-4.69); robustness variants 2.97-3.93. Writes `outputs/tables/validation.csv`,
  `outputs/notes/validation.md` and `outputs/validation_summary.json`. Make/tasks target `validation`, also part of
  `analyze`; the build workflow runs it.
  A parcel-level, claims-independent check against the Copernicus EMS EMSR229 radar flood extent (new download
  `harvey_extent` in `01_download.py`, DATA_SOURCES item 8) is reported as Table 3 panel B. On that layer the flag
  does not hold up (ratio 0.04), but 90.6% of parcels inside the extent were improved after 2017, and among older
  parcels the result is inconclusive (0.36, 0.00-1.63). The note explains why.
- Paper figures and tables (Task 9), all 300 dpi PNG + SVG: Figure 1 gains a parcel-level inset of northeast Houston
  (panel c, box drawn on panels a and b); new Figure 4 (Harvey validation: rates with intervals, and a ratio plot for
  the variants); Table 1 is now the key findings (`table1_key_findings.*`, from `key_findings.json`, replaces
  `table1_headline.*`); Table 2 is the 12-run sensitivity grid; new Table 3 (Harvey validation); the earlier
  one-parameter sensitivity table moves to Table S1 (`tableS1_sensitivity_variants.*`). Figure 3 lists the new steps.

- Performance and accessibility notes (Task 10): `outputs/notes/performance.md`, with raw results in
  `outputs/tables/perf_*.json`. `src/08_measure.mjs` gains `PROFILE=mobile` (390x844, Slow 4G, CPU 4x via the
  Chrome DevTools Protocol). New `src/08_check_a11y.mjs` (axe-core, keyboard walk, legend contrast) and its report
  `outputs/notes/a11y_check.md`. First load now requests 1 tile-file range (16 KB) instead of 7 (96 KB), because
  the tract layer is off by default. Open issue recorded: the orange parcel colour is 2.58:1 against the basemap
  (below WCAG 1.4.11's 3:1), with darker options computed.

- Methods and limitations brought in line with the code (Task 11): `outputs/notes/methods.md` gains the 12-run
  sensitivity grid, the Harvey validation design and results (with the Copernicus extent check), the map label,
  the default layers and the performance summary; the NRI sentence now gives computed shares (42.9% of tracts with
  residential parcels, holding 55.8% of residential parcels, rate *Relatively High* or above) instead of "most
  tracts". `outputs/notes/limitations.md` gains a section on what the Harvey validation does and does not show. The
  Key findings "method" link now points to `methods.md`.

### Fixed (accessibility)
- On phones the collapsed legend covered the map credits (OpenFreeMap / OpenMapTiles / OpenStreetMap, a licence
  requirement) and the scale bar; they now sit above it. Credit links are underlined; the compact credits button is
  32 px on touch screens. axe-core now reports no violations in the six states checked.

### Changed (numbering)
- The renter figure and table are now Figure 5 and Table 4 (`fig5_renter_share_hidden.*`,
  `table4_renter_exposure.*`), because Figure 4 and Table 3 are the Harvey validation.

### Fixed
- Header: the "About the data" button could be pushed off the right edge, and on phones the search row could run
  past the screen edge. Both happened with enlarged text or wide system fonts. Cause: the search box's built-in
  width, which grows with the font size, set a minimum that the header couldn't shrink past. Now the search box
  shrinks first, then the title is cut with an ellipsis. Below 761 px the header uses two rows (title and About,
  then search), and below 421 px the button reads "About" (accessible name still "About the data").

### Changed
- Legend and layers (Task 5): the parcel note now reads "Grey parcels appear when you zoom in further." (grey
  parcels are in the tiles from zoom 14). The *Tract claims* layer is off by default and its colour scale shows
  only while it is on; parcels stay on. The orange class on the map (legend and popup heading) is now labelled
  "Elevated tract-level flood history or risk rating (outside FEMA 100-year floodplain)"; the method text keeps "hidden risk", and
  the About dialog links the two. "or risk rating" was added after review, because 36% of these parcels
  (92,717 of 256,821, `phase5_headline.csv`) are flagged by the NRI rating alone, which is modelled risk, not history.
- Tract choropleth: new violet ramp with even lightness steps (OKLCH L 0.86 to 0.38). At county zoom on the light
  basemap, adjacent classes now differ by OKLab dE >= 9.3 (was 6.6) and the lowest class is visible (contrast 1.29:1
  vs 1.03:1). Opacity runs 0.8 at zoom 9 to 0.2 at zoom 14, plus thin dark tract outlines (shown only with the layer).
- Parcel popups (Task 6):
  - A new *Hidden-risk trigger* row: claims rate, NRI rating, both, neither, or not applicable inside the SFHA.
    It reads the parcel's own trigger code from the tiles (`t`), and the explanation sentence now uses the same code.
  - The limitation is now one line: "Tract-level figures describe the neighbourhood, not this property; not an
    official flood determination."
  - Checked in the browser for all five cases (SFHA, claims only, NRI only, both, neither).
- Keyboard access: with the map focused (Tab), the arrow keys pan and +/- zoom (MapLibre). A centre cross appears,
  and Enter or Space opens the details for what is under it. Focus moves to the popup's close button, and Escape
  closes the popup and returns focus to the map. Choosing a search result opens the details for that address, or
  announces that there is no parcel there and moves focus to the map. Popups have `role="dialog"`, and status
  messages are announced through a live region.
- Mobile popups: height capped (55% of the screen) with scrolling inside, a 44 px close button, the popup drawn
  above the map controls (they used to cover its close button), and the map moves so the popup has room.
- The map now sits inside a positioned `.stage` wrapper, so panels can overlay it without being placed in
  MapLibre's container. `git_commit()` moved into `src/common.py`.

### Earlier work in 1.0.0

### Added
- Author, ORCID and contact details, plus a "How to cite" block (map and code, with version and build ID) in the
  web map's About dialog and in the README.
- `CITATION.cff`, `.zenodo.json`, `CHANGELOG.md` and a `VERSION` file. The build adds `version` to `meta.json`.
- A "Required attribution" section in `DATA_SOURCES.md`.

### Changed
- The `LICENSE` copyright holder is now Shahbaz Ali Syed (MIT license, unchanged).
- The web map's About dialog shows the build ID and date, and names the FEMA NFHL source used
  ("FEMA MSC NFHL_48201C (official)").

## Development history before versioning
These are the development phases as committed to `main`, all dated 2026-12-13 to 2026-12-15.

- Phase 1 (`1e62cc6`): repository setup, reproducible downloads with checksums, inventory of the raw data.
- Phase 2 (`bfe2444`): analysis layers prepared in EPSG:3081.
- Phase 3 (`dd02d94`): residential parcels classified by FEMA flood zone.
- Phase 4 (`0d105c2`): tract claims history and NRI ratings joined to parcels.
- Phase 5 (`aa987a5`): core hidden-risk analysis.
- Phase 6 (`f0e5096`): sensitivity analysis of the hidden-risk count.
- Phase 7 (`5fa2b1f`): figures, tables and the main hidden-risk definition.
- Phase 8 (`a3e1ae2`, `a4cdb6c`, `d23caab`, `7db113a`): web export, PMTiles build, MapLibre web map, deployment
  workflow, local preview server, tile statistics, and a backup copy of the tiles on GitHub Pages.
- `2fd0a65`: Phases 2–7 re-run with the official FEMA NFHL (NFHL_48201C), replacing the development fallback.
