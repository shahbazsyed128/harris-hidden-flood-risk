# Methods

Draft methods text for the paper *Hidden Flood Risk Outside the Floodplain: A Parcel-Level, Open Web Map for
Home Buyers in Harris County, Texas*. Every number here comes from a script in `src/`; the per-phase reports in
`outputs/notes/phase*.md` give the full tables. Sources, download dates, checksums and licences are in
`DATA_SOURCES.md` and `data/download_manifest.csv`.

## 1. Study area and data

The study area is Harris County, Texas (4,586 km² including water), divided into 1,115 2020 census tracts.
Only public data is used:

| Data | Version used | Role |
|---|---|---|
| HCAD parcels and appraisal accounts | October 2026 parcels; tax-year 2026 accounts | residential parcels |
| FEMA National Flood Hazard Layer (NFHL), DFIRM 48201C | Map Service Center product dated 2026-05-17 (161 FIRM panels, effective 2007-06-18 to 2019-11-15) | 100-year (SFHA) and 500-year flood zones |
| OpenFEMA FIMA NFIP Redacted Claims v3 | Harris County claims, years of loss 1978-2026 (170,862 claims) | flood-claims history |
| FEMA National Risk Index (NRI) | v1.20 (December 2025), census tracts | modelled flood risk rating |
| Census TIGER/Line tracts and 2020-2010 tract relationship file | 2020 and 2010 | analysis units; claims crosswalk |
| ACS 5-year, table B25003 (renter extension) | 2020-2024 | renter and owner households |
| USGS 3DEP 1 arc-second DEM, USGS NHD (HU4 1204), NLCD 2021 impervious (Phase 9 only) | downloaded 2026-12-15 | predictors for the model estimate |

All layers are projected to NAD83 / Texas State Mapping System (EPSG:3081) for analysis. Web outputs are in
WGS 84 (EPSG:4326).

## 2. Residential parcels

An HCAD parcel is residential when at least one linked account (`LOWPARCELID` or `HCAD_NUM_1` joined to the
account table) has state class A1, A2, A4, B1, B2, B3, B4, Z1, Z2, Z3, Z4 or Z5 (single-family, mobile home,
multifamily and residential condominium classes). Polygons that share a `LOWPARCELID` were merged (2,569 groups).
Invalid geometries were repaired, and parcels whose interior point lies outside the county were dropped (183).
The result is **1,187,482 residential parcels**, representing 1,251,964 residential accounts (units). 97.1% of
the parcels are class A1 (single-family). Each parcel gets one interior point (`point_on_surface`), which always
lies inside the polygon.

## 3. FEMA flood-zone class of each parcel

Hazard polygons from `S_FLD_HAZ_AR` are grouped into three classes:

- **SFHA_100YR**: `FLD_ZONE` in A, A99, AE, AH, AO, AR, V, VE (the Special Flood Hazard Area);
- **ZONE_500YR**: zone X with subtype "0.2 PCT ANNUAL CHANCE FLOOD HAZARD";
- **MINIMAL**: all other zones, or no mapped hazard.

The main method assigns the class of the polygon containing the parcel's interior point. As a check, each parcel's
area share in each class was also computed; the class with at least 50% of the area agrees with the interior-point
class for **99.65%** of parcels. By interior point, 97,259 parcels (8.19%) are in the SFHA, 147,874 (12.45%) in
the 500-year zone and 942,349 (79.36%) in neither.

## 4. Tract-level flood history and risk

**Claims.** Each NFIP claim carries a block-group `censusGeoid` whose census vintage is not documented; the IDs
mix 2010 and 2020 tracts. Claims are assigned to 2020 tracts as follows: an ID present in both vintages whose
tract did not change keeps its tract; a 2010 ID is split over the 2020 tracts it overlaps, weighted by the share
of the 2010 tract's residential parcels in each (Census land-area overlap where a 2010 tract has no residential
parcels); a 2020-only ID keeps its tract. This assigns 169,941.0 of 170,862 claims (99.46%) and 99.88% of building
payments. For each tract the main measure is **claims per 1,000 residential parcels** (all years). Variants use
claims since 2000, residential-occupancy claims only, and claims per 1,000 residential accounts.

**NRI.** Each tract gets the higher of its NRI *Inland Flooding* (`IFLD_RISKR`; called Riverine Flooding before
v1.20) and *Coastal Flooding* (`CFLD_RISKR`) ratings. 73 tracts rate *Very High*.

## 5. Hidden-risk definition

A residential parcel is **hidden risk** when

> its interior point is **outside** the SFHA, **and** its 2020 tract either
> (a) has claims per 1,000 residential parcels at or above the 75th percentile of tracts with at least 50
> residential parcels (**203.4**), or
> (b) has an NRI flood rating of **Very High**.

The 50-parcel minimum keeps tracts with tiny denominators (for example industrial or park tracts) from setting
or meeting the threshold; such tracts can still meet the NRI trigger. 255 tracts meet the claims trigger and 73
the NRI trigger. The rule is implemented once (`HiddenRiskRule` in `src/common.py`) and reused by the analysis,
the sensitivity runs and the web export, so the map and the paper cannot disagree.

The NRI threshold was set at *Very High* after the sensitivity analysis: the brief's original threshold
(*Relatively High* or above) flags 55.2% of all residential parcels, because most Harris County tracts rate high
on the national scale, and so does not separate neighbourhoods within the county.

## 6. Analysis and sensitivity

`src/05_analysis.py` counts hidden-risk parcels and accounts by trigger and FEMA class, and measures how NFIP
claims split between tracts where most residential parcels are outside the SFHA and the rest. As an independent,
claim-level check it also tabulates the flood zone each claimed policy was rated in (`ratedFloodZone`).

`src/06_sensitivity.py` reruns the rule 21 times, changing one parameter at a time: the claims percentile (P66.7,
P90), the claims measure (since 2000, residential occupancy, per account), the minimum tract size (none, 25, 100),
the NRI threshold, which triggers are used (claims only, NRI only, both required), and the SFHA test (area overlap
of ≥ 1%, ≥ 50%, ≥ 75% instead of the interior point).

**Renter extension.** `src/06_renter_exposure.py` joins ACS 2020-2024 table B25003 to the 2020 tracts and compares
the share of the county's renter and owner households living in tracts that contain at least one hidden-risk
parcel. Margins of error use the Census Bureau's formulas for sums and proportions; tract renter shares with a
coefficient of variation above 30% are flagged as unreliable.

## 7. Web map

`src/08_export.py` writes one record per parcel: its polygon, FEMA class, hidden-risk flag, trigger,
zone label and tract ID, and nothing else (no owner, address or account number). `src/08_tiles.sh` builds
vector tiles with tippecanoe 2.79.0 into a single PMTiles archive (58.4 MB, 5,150 tiles, zooms 6-15). Parcels
appear from zoom 12 (only SFHA and hidden-risk parcels at zooms 12-13; all parcels from zoom 14); tracts are a
separate layer. Tract statistics for the popups are a small JSON file keyed by tract ID.

The site is static (HTML, CSS and JavaScript with MapLibre GL JS 6.22.0 and the pmtiles 4.5.0 library, both
vendored, no API keys). It is hosted on GitHub Pages; the tile archive is served from Cloudflare R2, with a copy
on GitHub Pages used automatically when R2 cannot be reached. The browser fetches only the byte ranges of the
tiles it needs (HTTP range requests). The basemap is OpenFreeMap (OpenStreetMap data) and address search uses
Photon (OpenStreetMap). A GitHub Actions workflow rebuilds data, tiles and site from the raw sources and records
tile statistics (`src/08_tile_stats.py`) and load times (`src/08_measure.mjs`: 5 cold-cache runs in headless
Chromium on a US runner). Median first load: map ready 2,558 ms after navigation, 96 KB of tile data in 7
requests; a jump to street level (zoom 15) was ready in 1,520 ms with 6 tile requests (62 KB).

Each parcel popup states the FEMA zone, which trigger (if any) made the parcel hidden risk, the tract's claims,
payments and NRI rating, and a plain-language explanation, with the note that tract figures describe the
neighbourhood and are not an official flood determination.

## 8. Model estimate (Phase 9, optional)

`src/09_ml_optional.py` asks whether public physical data can tell which tracts have a high claims history.
The unit is the 1,017 tracts with at least 50 residential parcels; the target is the claims trigger of the rule
(255 positive, 25.1%). Predictors are computed on a 30 m grid in EPSG:3081 and averaged per tract: mean
elevation, slope, height above the nearest mapped stream (DEM minus the DEM value of the nearest stream cell,
a simple proxy for HAND, not flow-routed), share of land less than 2 m above the nearest stream, distance to the
nearest stream, stream and ditch density (NHD StreamRiver, ArtificialPath, CanalDitch, Drainageway and Connector
lines), mean impervious surface (NLCD 2021), and the shares of the tract's residential parcels in the SFHA and
the 500-year zone. Three feature sets are compared: **P** (physical predictors only), **A** (P plus the two FEMA
shares) and **B** (A plus the NRI inland and coastal scores).

Models are a random forest (500 trees, at least 5 tracts per leaf) and a logistic regression on standardized
predictors. Validation is **spatial**: tract centroids are grouped into 10 k-means clusters and whole clusters are
held out (5 folds), repeated with 5 seeds, so a tract is never scored by a model trained on its neighbours.
Random stratified 5-fold CV is reported only to show the optimism of ignoring spatial structure. AUC, Brier
score and permutation importance are all computed on held-out folds.

Under spatial CV the random forest reaches AUC 0.762 ± 0.075 with set A, 0.759 ± 0.076 with set B and
0.677 ± 0.080 with set P. The SFHA share alone reaches 0.757 ± 0.060 and the NRI inland score alone
0.566 ± 0.058. Random CV gives 0.79 for the random forest, so ignoring spatial structure overstates skill by
about 0.03. The web map shows the set-A out-of-fold probability as an optional layer labelled "Model estimate
(experimental)"; it states that it is an estimate and not an official flood determination.

## 9. Reproducibility

Every step is a script; there are no manual GIS steps. Package versions are pinned (`requirements.txt`,
`requirements.lock`; Python 3.11). Raw files are downloaded by `src/01_download.py`, which records URL, UTC time,
size and SHA-256 of each file. `make all` (or `python tasks.py all` on Windows) rebuilds every table, figure and
note of Phases 1-7 and 10; `make ml` adds the optional model (about 16 minutes on a laptop); the GitHub
Actions workflow `build-site.yml` rebuilds the web map from scratch. The official FEMA NFHL
product could not be downloaded from the development network (outside the US), so it was fetched by the
`fetch-nfhl.yml` workflow on a US runner; its SHA-256 is recorded in the manifest.
