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
| HCAD parcels and appraisal accounts [@hcad] | October 2026 parcels; tax-year 2026 accounts | residential parcels |
| FEMA National Flood Hazard Layer (NFHL), DFIRM 48201C [@nfhl] | Map Service Center product dated 2026-05-17 (161 FIRM panels, effective 2007-06-18 to 2019-11-15) | 100-year (SFHA) and 500-year flood zones |
| OpenFEMA FIMA NFIP Redacted Claims v3 [@nfip_claims] | Harris County claims, years of loss 1978-2026 (170,862 claims) | flood-claims history |
| FEMA National Risk Index (NRI) [@nri] | v1.20 (December 2025), census tracts | modelled flood risk rating |
| Census TIGER/Line tracts and 2020-2010 tract relationship file [@tiger] | 2020 and 2010 | analysis units; claims crosswalk |
| ACS 5-year, table B25003 (renter extension) [@acs] | 2020-2024 | renter and owner households |
| Copernicus EMS Rapid Mapping EMSR229, AOI01 Houston, delineation v2 [@copernicus] | radar imagery of 2017-08-28 | Harvey flood extent (validation only) |
| USGS Harvey inundation polygon, San Jacinto basin [@usgs_harvey]; USGS STN high-water marks, event 180 [@usgs_stn] | 2017-08-25 to 2017-09-01; 586 Harris marks | Harvey flood extent from water levels (validation only) |
| USGS 3DEP 1 arc-second DEM [@dem], USGS NHD (HU4 1204) [@nhd], NLCD 2021 impervious [@nlcd] (Phase 9 only) | downloaded 2026-12-15 | predictors for the model estimate |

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
(*Relatively High* or above) flags 55.2% of all residential parcels. 42.9% of tracts with residential parcels, holding 55.8% of
residential parcels, rate *Relatively High* or above on the national scale (`outputs/sensitivity_summary.json`), so that threshold
does little to separate neighbourhoods within the county.

## 6. Analysis and sensitivity

`src/05_analysis.py` counts hidden-risk parcels by trigger and FEMA class and measures how NFIP claims split between
tracts where most residential parcels are outside the SFHA and the rest. As a claim-level check independent of
tracts, it also tabulates the flood zone each claimed policy was rated in (`ratedFloodZone`).

`src/06_sensitivity.py` reruns the rule 21 times, changing one parameter at a time:

- the claims percentile (P66.7, P90);
- the claims measure (since 2000, residential occupancy, per account);
- the minimum tract size (none, 25, 100);
- the NRI threshold;
- the triggers used (claims only, NRI only, both required);
- the SFHA test (area overlap of ≥ 1%, ≥ 50% or ≥ 75%).

`src/06_sensitivity_grid.py` crosses the three choices that matter most in 12 runs: claims threshold (P66.7, P75,
P90), NRI threshold (*Very High*; *Relatively High* or above) and SFHA test (interior point; ≥ 50% overlap). The
script checks that runs changing a single choice equal the matching one-at-a-time runs.

**Hurricane Harvey validation.** `src/06_validation_harvey.py` asks whether the flag would have pointed to the right
places before Harvey made landfall on 25 August 2017.

- **Trigger.** The claims trigger is rebuilt from claims with `yearOfLoss` before 2017 only, with the same rule,
  50-parcel minimum and tract assignment.
- **Outcome.** The outcome is the Harris County claims with `floodEvent` "Hurricane Harvey".
- **Grouping.** Each Harvey claim is grouped by `floodZoneCurrent`. A or V zones count as SFHA. B, C or X zones count
  as hidden risk if the claim's tract meets the pre-2017 trigger, otherwise as neither.
- **Rates and intervals.** Rates divide by the residential parcels in the same group, using today's interior-point
  class. 95% intervals come from a cluster bootstrap over tracts (2,000 resamples).
- **Robustness variants:** the rated instead of the current flood zone; residential-occupancy claims only;
  thresholds P66.7 and P90; adding the NRI trigger; only tracts where at least 95% of parcels lie on FIRM panels
  effective before Harvey; and a tract-level version that uses no claim flood zone.

**Insurance take-up.** `src/06_policies.py` uses the OpenFEMA NFIP Redacted Policies v3 [@nfip_policies]: 4,952,201
Harris County records from 2009 onwards. It counts residential policies in force on 25 August 2017 (effective date ≤
day < termination date) and places them in tracts with the same functions as the claims. This gives Harvey claims
per policy in force, and an insurance-adjusted trigger based on 2010-2016 claims per 1,000 policy-years.

**Independent flood extents.** Three sources use no claims:

- **Copernicus radar.** The Copernicus EMS EMSR229 radar flood extent (COSMO-SkyMed, 28 August 2017, 100 m):
  whether a parcel's interior point lies inside it, or within 100 m of it.
- **USGS inundation polygon.** The USGS Harvey inundation polygon for the San Jacinto basin, compared within its
  mapped boundary.
- **USGS high-water marks.** Whether a parcel lies within 250 m or 500 m of one of the county's USGS STN Harvey
  high-water marks.

For the first two sources, the comparison is also repeated for parcels whose HCAD year improved (`yr_impr`) is 2017
or earlier.

**Buyouts.** `src/06_buyouts.py` matches the 4,559 HCFCD buyout lots [@hcfcd] to residential parcels by HCAD account
and interior point. Only 21 residential parcels match, because most lots are now exempt land. Removing them changes
the hidden-risk count by one parcel and leaves the claims trigger and the Harvey ratio unchanged.

**Renter extension.** `src/06_renter_exposure.py` joins ACS 2020-2024 table B25003 to the 2020 tracts and compares
the share of the county's renter and owner households living in tracts with at least one hidden-risk parcel. Margins
of error follow the Census Bureau's formulas. Tract renter shares with a coefficient of variation above 30% are
flagged as unreliable.

## 7. Web map

`src/08_export.py` writes one record per parcel: its polygon, FEMA class, hidden-risk flag, trigger, zone label and
tract ID. Owner names, addresses and account numbers are not included. `src/08_tiles.sh` builds vector tiles with
tippecanoe 2.79.0 into a single PMTiles archive.

The site is static and needs no API keys. It uses MapLibre GL JS 6.22.0 and the pmtiles 4.5.0 library and is hosted
on GitHub Pages. The tile archive is served from Cloudflare R2, with a GitHub Pages copy as fallback, and browsers
fetch only the tile byte ranges they need. The basemap is OpenFreeMap and address search uses Photon (both built on
OpenStreetMap). A GitHub Actions workflow rebuilds data, tiles and site from the raw sources. It also measures load
times: 5 cold-cache runs in headless Chromium.

On the map, the hidden-risk class is labelled "Elevated tract-level flood history or risk rating (outside FEMA
100-year floodplain)", because the flag describes the tract, not the parcel.

## 8. Model estimate

`src/09_ml_optional.py` asks whether public physical data can tell which tracts have a heavy claims history. The
unit is the 1,017 tracts with at least 50 residential parcels; the target is the rule's claims trigger.

Predictors are computed on a 30 m grid and averaged per tract:

- mean elevation and slope;
- height above the nearest mapped stream (the DEM minus the DEM value of the nearest stream cell; a simple proxy for
  HAND, not flow-routed);
- share of land less than 2 m above the nearest stream;
- distance to the nearest stream;
- stream and ditch density (NHD lines);
- mean impervious surface;
- the shares of the tract's residential parcels in the SFHA and the 500-year zone.

Three feature sets are compared: **P** (physical predictors only), **A** (P plus the two FEMA shares) and **B** (A
plus the NRI inland and coastal scores).

The models are a random forest (500 trees, at least 5 tracts per leaf) and a logistic regression on standardized
predictors. Validation is **spatial**: tract centroids are grouped into 10 k-means clusters, and whole clusters are
held out in 5 folds, repeated with 5 seeds. Random stratified cross-validation is reported only for comparison. AUC,
Brier score and permutation importance are computed on held-out folds.

## 9. Reproducibility

Figure 3 shows the pipeline from public downloads to the web map. Every step is a script; there are no
manual GIS steps. Package versions are pinned (Python 3.11). `src/01_download.py`
records the URL, time, size and SHA-256 checksum of each raw file. `make all` (or `python tasks.py all` on Windows)
rebuilds every table and figure, and a GitHub Actions workflow rebuilds the web map from scratch.
