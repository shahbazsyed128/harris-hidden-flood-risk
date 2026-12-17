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
| Copernicus EMS Rapid Mapping EMSR229, AOI01 Houston, delineation v2 | radar imagery of 2017-08-28 | Harvey flood extent (validation only) |
| USGS Harvey inundation polygon, San Jacinto basin (doi:10.5066/F7VH5N3N); USGS STN high-water marks, event 180 | 2017-08-25 to 2017-09-01; 586 Harris marks | Harvey flood extent from water levels (validation only) |
| USGS 3DEP 1 arc-second DEM, USGS NHD (HU4 1204), NLCD 2021 impervious (Phase 9 only) | downloaded 2026-12-15 | predictors for the model estimate |

All layers are projected to NAD83 / Texas State Mapping System (EPSG:3081) for analysis. Web outputs are in
WGS 84 (EPSG:4326).

## 2. Residential parcels

An HCAD parcel is residential when at least one linked account (`LOWPARCELID` or `HCAD_NUM_1` joined to the
account table) has state class A1, A2, A4, B1, B2, B3, B4, Z1, Z2, Z3, Z4 or Z5 (single-family, mobile home,
multifamily and residential condominium classes). Polygons that share a `LOWPARCELID` were merged (2,570 groups).
Invalid geometries were repaired, and parcels whose interior point lies outside the county were dropped (183).
The result is **1,187,472 residential parcels**, representing 1,251,953 residential accounts (units). 97.1% of
the parcels are class A1 (single-family). Each parcel gets one interior point (`point_on_surface`), which always
lies inside the polygon.

## 3. FEMA flood-zone class of each parcel

Hazard polygons from `S_FLD_HAZ_AR` are grouped into three classes:

- **SFHA_100YR**: `FLD_ZONE` in A, A99, AE, AH, AO, AR, V, VE (the Special Flood Hazard Area);
- **ZONE_500YR**: zone X with subtype "0.2 PCT ANNUAL CHANCE FLOOD HAZARD";
- **MINIMAL**: all other zones, or no mapped hazard.

The main method assigns the class of the polygon containing the parcel's interior point. As a check, each parcel's
area share in each class was also computed; the class with at least 50% of the area agrees with the interior-point
class for **99.65%** of parcels. By interior point, 97,258 parcels (8.19%) are in the SFHA, 147,875 (12.45%) in
the 500-year zone and 942,339 (79.36%) in neither.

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

> its interior point is **outside** the SFHA, **and** its 2020 tract has claims per 1,000 residential parcels at
> or above the 75th percentile of tracts with at least 50 residential parcels (**203.4**).

The 50-parcel minimum keeps tracts with tiny denominators (for example industrial or park tracts) from setting
or meeting the threshold. 255 tracts meet the claims trigger. The rule is implemented once (`HiddenRiskRule` in `src/common.py`) and reused by the analysis,
the sensitivity runs and the web export, so the map and the paper cannot disagree.

The brief also had a second trigger, an NRI flood rating of *Relatively High* or above, later narrowed to *Very
High*. Since December 2026 the NRI is no longer part of the main definition; it is shown on the map for information
and tested as a sensitivity variant. At *Relatively High* or above it flags 55.2% of all residential parcels:
42.9% of tracts with residential parcels, holding 55.8% of residential parcels, rate that high on the national
scale (`outputs/sensitivity_summary.json`). Even at *Very High*, the NRI inland score barely separates high-claims
tracts (Phase 9, AUC 0.566); claims OR *Very High* would add 92,717 parcels (+56.5%) and lowers the Harvey ratio
(3.11 vs 3.30); and the NRI cannot be rebuilt as of 2016 for the Harvey test.

## 6. Analysis and sensitivity

`src/05_analysis.py` counts hidden-risk parcels and accounts by FEMA class (and the parcels an NRI trigger would add), and measures how NFIP
claims split between tracts where most residential parcels are outside the SFHA and the rest. As an independent,
claim-level check it also tabulates the flood zone each claimed policy was rated in (`ratedFloodZone`).

`src/06_sensitivity.py` reruns the rule 18 times, changing one parameter at a time: the claims percentile (P66.7,
P90), the claims measure (since 2000, residential occupancy, per account), the minimum tract size (none, 25, 100),
an added NRI trigger (claims OR *Very High*, *Relatively High* or above, *Relatively Moderate* or above, or the
inland rating alone at *Very High*), the NRI alone, both triggers required, and the SFHA test (area overlap of ≥ 1%,
≥ 50%, ≥ 75% instead of the interior point).

`src/06_sensitivity_grid.py` crosses the three choices that matter most: claims threshold (P66.7, P75, P90) × NRI
trigger (none; OR *Very High*) × SFHA test (interior point; ≥ 50% area overlap), 12 runs. The
script checks that the runs changing a single choice equal the matching rows of the one-at-a-time analysis and stops
if they differ. The hidden-risk share of residential parcels ranges from 4.4% to 19.6% with the claims trigger alone, and
from 12.9% to 26.4% with the NRI *Very High* trigger added. The SFHA test hardly matters (≥ 50% overlap instead of
the interior point: -264 parcels, Jaccard agreement 0.995). Tracts meeting the claims trigger hold 77.7% of the county's
assigned claims in every run (Table 2).

**Hurricane Harvey validation.** `src/06_validation_harvey.py` asks whether the flag would have pointed to the
right places before Harvey (landfall 25 August 2017). It rebuilds the claims trigger from claims with `yearOfLoss`
before 2017 only, on the housing stock as of 2017 (the 1,043,497 residential parcels with HCAD `yr_impr` <= 2017;
same rule and 50-parcel minimum; the P75 threshold becomes 146.4 claims per 1,000 parcels; 253 tracts, Jaccard
agreement 0.770 with the all-years trigger), using the same tract assignment functions as Phase 4. The
outcome is the 48,993 Harris County claims with `floodEvent` "Hurricane Harvey" (48,977 placed in a tract). Each
Harvey claim is grouped by `floodZoneCurrent` ("flood zone derived from the FIRM where the insured property is
currently located"): A or V zones count as SFHA; B, C or X zones count as hidden risk if the claim's tract meets
the pre-2017 trigger, otherwise as neither. The rate divides by the 2017 residential parcels in the same group (today's
interior-point class). 95% intervals come from a cluster bootstrap over tracts (2,000 resamples, seed 20170825).
Outside the SFHA, Harvey claims per 1,000 parcels were 58.0 in the pre-2017 hidden-risk group and 17.6 in the rest,
a rate ratio of **3.30 (95% CI 2.63-4.13)**; inside the SFHA the rate was 289.6. The hidden-risk group holds 16.1%
of residential parcels outside the SFHA and received 38.8% of the Harvey claims made outside it. Robustness
variants keep the ratio between 2.55 and 3.72: `ratedFloodZone` instead of the current zone, residential-occupancy
claims only, thresholds P66.7 and P90, adding the NRI trigger, only tracts where at least 95% of parcels lie
on FIRM panels effective before Harvey, today's parcels (3.72, 2.91-4.72) and triggers from claims before 2015 or
2010. A tract-level version that uses no claim flood zone gives 4.33. The
all-years trigger shown on the map gives 4.56, but it includes Harvey and is reported only to size that circularity.

**Claims per insured home.** `src/06_policies.py` (optional, OpenFEMA NFIP Redacted Policies v3, 4,952,201 Harris
records from 2009) counts residential policies in force (`policyCount`, effective date ≤ day < termination date)
on 25 August 2017, placed in 2020 tracts with the same functions as the claims. Outside the SFHA, flagged tracts had
282 residential policies per 1,000 parcels and other tracts 160. Harvey claims per 1,000 policies in force were 197
in the flagged group and 103 in the rest, a ratio of 1.92 (95% CI 1.53-2.37), against 3.30 per parcel; an
insurance-adjusted trigger (2010-2016 claims per 1,000 policy-years, P75) gives 1.79 (1.44-2.24).

As a claims-independent check, the same groups were compared on the observed flood extent of Copernicus EMS
activation EMSR229 (COSMO-SkyMed radar, 28 August 2017, 100 m source resolution). Only 1.5% of residential parcels
fall inside it, 90.6% of those have an HCAD year improved (`yr_impr`) after 2017, and 5 tracts in far west Harris
County hold 90% of them. Hidden-risk parcels were less often inside the extent than other parcels outside the SFHA
(ratio 0.04, 95% CI 0.00-0.29). Among parcels improved by 2017 (1,710 inside the extent) the result is inconclusive
(0.39, 0.01-1.53). The radar layer mostly records flooding of land that was built on after Harvey and that had no
earlier claims history, so it cannot test the flag for existing homes (Table 3, panel B;
`outputs/notes/validation.md`).

A second claims-independent check uses USGS data built from water levels on the ground (Table 3, panel C). The
USGS inundation polygon for the San Jacinto basin was made by adding each surveyed high-water mark's height above
ground to a terrain model. Inside its mapped boundary (north Harris; 257,199 residential parcels in 152 tracts, 17
of them flagged), 190.4 per 1,000 hidden-risk parcels were inside the polygon vs 99.3 per 1,000 other parcels outside
the SFHA: a ratio of 1.92 (95% CI 0.92-3.49), and 2.01 (1.00-3.75) among parcels improved by 2017. County-wide, the
share of residential parcels within 250 m of one of the 586 USGS STN Harvey high-water marks gives a ratio of 3.58
(1.85-6.07); within 500 m, 2.82 (1.84-4.11).

**Buyouts.** `src/06_buyouts.py` matches the 4,559 HCFCD buyout lots to the residential parcels by HCAD account and
by interior point. Only 21 residential parcels match (4,459 lots are now HCAD state class X1, exempt). Removing them
leaves the threshold and the 255 claims-trigger tracts unchanged and the hidden-risk count at 164,102 (published
164,103). Adding the 1,238 lots bought out after Harvey back to the Harvey denominators changes the ratio from 3.718
to 3.717 (`outputs/notes/buyouts.md`).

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
Chromium on a US runner). Median first load of the first deployed build: map ready 2,558 ms after navigation,
96 KB of tile data in 7 requests; a jump to street level (zoom 15) was ready in 1,520 ms with 6 tile requests
(62 KB). With the tract layer off by default (current build), the first load fetches only the archive header
(1 request, 16 KB). On a phone profile throttled to "Slow 4G" with a 4x slower CPU, the deployed site was ready in
7.6 s, set mostly by bytes (MapLibre and the basemap); details and accessibility checks (axe-core, keyboard, colour
contrast) are in `outputs/notes/performance.md`.

On the map the hidden-risk class is labelled "Heavy tract-level flood-claims history (outside FEMA 100-year
floodplain)", because the flag describes the tract. The parcel layer is on by default; the tract claims, renter and model layers are off. Each parcel popup
states the FEMA zone, whether the tract meets the claims trigger, the tract's claims, payments and NRI rating
(for information, not part of the flag), and a plain-language explanation, with the note that tract figures describe the neighbourhood and
are not an official flood determination. Popups open by click, by keyboard (Enter on the parcel under the centre
crosshair) and from address search.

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
note of Phases 1-7 and 10 (figures are written byte-identically on reruns); `make ml` adds the optional model (about 16 minutes on a laptop); the GitHub
Actions workflow `build-site.yml` rebuilds the web map from scratch. The official FEMA NFHL
product could not be downloaded from the development network (outside the US), so it was fetched by the
`fetch-nfhl.yml` workflow on a US runner; its SHA-256 is recorded in the manifest.
