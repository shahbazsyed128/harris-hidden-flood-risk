# Data sources

All datasets are public. Raw files are **not** committed. They are re-created by `python src/01_download.py`.
The exact URL, UTC download time, byte size, SHA-256 checksum and server `Last-Modified` header of every
file are recorded automatically in [`data/download_manifest.csv`](data/download_manifest.csv), which **is**
committed. The **download date** for each source below is the date that file records.

All URLs were verified against the live servers on **2026-12-13**.

---

## 1. Harris County parcels and appraisal accounts: Harris Central Appraisal District (HCAD)

| Item | Value |
|---|---|
| Landing pages | https://hcad.org/hcad-online-services/pdata/ ; GIS: https://hcad.org/pdata/pdata-gis-downloads.html ; tables: https://hcad.org/pdata/pdata-property-downloads.html |
| Parcels (dated snapshot) | https://download.hcad.org/data/GIS/Parcels_2026_Oct.zip (shapefile, 212,259,011 bytes, Last-Modified 2026-10-05) |
| Account table | https://download.hcad.org/data/CAMA/2026/Real_acct_owner.zip (contains `real_acct.txt`; tax year 2026, certified) |
| Code lookups | https://download.hcad.org/data/CAMA/2026/Code_description_real.zip (contains the state class descriptions) |
| Field documentation | https://hcad.org/assets/uploads/pdf/resources/2026/GIS-ReadMeV3.pdf |
| Format | The Oct 2026 snapshot is a **File Geodatabase** (`Parcels.gdb`, layer `Parcels`, 1,546,850 MultiPolygon Z features), not the shapefile that the ReadMe describes |
| Key fields | Parcels: **`HCAD_NUM_1`** (account; named `HCAD_NUM` in the ReadMe), `LOWPARCELID`, `Stacked` (float 0/1). `real_acct.txt`: `acct`, `state_class`. Join: `LOWPARCELID` = `acct` matches 100% of polygons; `HCAD_NUM_1` = `acct` matches 99.3% (10,793 nulls). Values are 13 digits; trim whitespace before joining. |
| Native CRS | NAD83 Texas State Plane South Central, US ft (EPSG:2278) |
| License / terms | **No open license is published.** Disclaimer: https://hcad.org/hcad-help/hcad-disclaimer/ . The GIS ReadMe says the data are "for informational purposes and may not have been prepared for or be suitable for legal, engineering, or surveying purposes. It does not represent an on-the-ground survey and only represents the approximate location of property boundaries." This project redistributes only **derived** attributes (flood class, tract metrics) and never owner names. |
| Suggested citation | Harris Central Appraisal District (2026). *Parcels (October 2026) and Real Property Account Data, Tax Year 2026.* Houston, TX. Retrieved [download date] from https://hcad.org/hcad-online-services/pdata/ |

Alternative considered: TxGIO StratMap Land Parcels 2026 (CC0-1.0), collection
`1d33dafb-6e9c-40ac-887d-f4577909ed9b`, Harris file
`https://data.geographic.texas.gov/1d33dafb-6e9c-40ac-887d-f4577909ed9b/resources/stratmap26-landparcels_48201_lp.zip`.
It was not used because it has no confirmed residential (state class) field and its host was unreachable from the
development network.

## 2. FEMA National Flood Hazard Layer (NFHL), Harris County (DFIRM 48201C)

| Item | Value |
|---|---|
| Official source | FEMA Flood Map Service Center: https://msc.fema.gov/portal/advanceSearch |
| Scriptable product URL | https://msc.fema.gov/portal/downloadProduct?productID=NFHL_48201C (pattern documented in FEMA's "Hazard Products Direct Download" guidance) |
| Layer / fields | `S_FLD_HAZ_AR`: `FLD_ZONE`, `ZONE_SUBTY`, `SFHA_TF` |
| License | U.S. Government work, public domain. |
| Suggested citation | Federal Emergency Management Agency (2026). *National Flood Hazard Layer, Harris County, TX (48201C).* Retrieved [download date] from https://msc.fema.gov/ |
| **Access issue** | `msc.fema.gov` and `hazards.fema.gov` reset every TLS connection from the development network (outside the US), so the product URL could not be verified. Use the GitHub Actions workflow `.github/workflows/fetch-nfhl.yml` (US runner) to obtain the official file. |
| Development fallback (not for publication) | Esri Living Atlas, *USA Flood Hazard Areas* (a redistribution of the NFHL, Esri Master License Agreement, **retiring December 2027**): https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Flood_Hazard_Reduced_Set_gdb/FeatureServer/0 , filter `DFIRM_ID='48201C'` (9,545 features on 2026-12-13). The "reduced set" contains hazard polygons only, with no area of minimal hazard. This does not change the classification, because MINIMAL is defined as "no mapped hazard". Used only when `--nfhl-fallback esri` is passed, and flagged as such in the manifest. |

## 3. FEMA National Risk Index (NRI), census tracts, v1.20 (December 2025)

| Item | Value |
|---|---|
| Landing page | https://www.fema.gov/about/openfema/data-sets/national-risk-index-data |
| File | https://www.fema.gov/about/reports-and-data/openfema/nri/v120/NRI_Table_CensusTracts.zip (634,546,861 bytes; all US; contains the CSV, a data dictionary and metadata PDF) |
| Key fields | `TRACTFIPS` (11-digit), `STCOFIPS`; **Inland Flooding** `IFLD_RISKS` (score), `IFLD_RISKR` (rating); **Coastal Flooding** `CFLD_RISKS`, `CFLD_RISKR` |
| Note | In v1.20 the former *Riverine Flooding* (`RFLD_*`) hazard is named **Inland Flooding** (`IFLD_*`). The project brief's "riverine flooding" is implemented with `IFLD_*`. |
| License / terms | U.S. Government work; OpenFEMA terms: https://www.fema.gov/about/openfema/terms-conditions |
| Suggested citation | Federal Emergency Management Agency (2025). *National Risk Index, Census Tracts, v1.20.* Retrieved [download date] from https://www.fema.gov/about/openfema/data-sets/national-risk-index-data |

## 4. OpenFEMA FIMA NFIP Redacted Claims, v3 (`NfipClaims`)

| Item | Value |
|---|---|
| Data page / dictionary | https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3 |
| API | https://www.fema.gov/api/open/v3/NfipClaims (the v2 endpoint `FimaNfipClaims` no longer exists) |
| File used | https://www.fema.gov/about/reports-and-data/openfema/v3/NfipClaimsV3.parquet (all US; filtered locally to `countyCode == '48201'`) |
| Key fields | `state`, `countyCode`, `censusGeoid` (12-digit **block group**; tract = first 11 digits), `yearOfLoss`, `dateOfLoss`, `buildingDamageAmount`, `amountPaidOnBuildingClaim`, `occupancyType`, `latitude`/`longitude` (rounded to 0.1°) |
| Vintage caveat | The census vintage of `censusGeoid` is not documented, and the IDs are a mix of 2010 and 2020 vintages. Phase 4 assigns claims to 2020 tracts using the Census relationship file (item 5). |
| Required notice | "This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved from the Agency's website(s)." |
| Suggested citation | Federal Emergency Management Agency (2026). *OpenFEMA Dataset: FIMA NFIP Redacted Claims - v3.* Retrieved [download date/time] from https://www.fema.gov/api/open/v3/NfipClaims |

## 5. U.S. Census Bureau TIGER/Line and tract relationship files

| Item | Value |
|---|---|
| 2020 tracts, Texas | https://www2.census.gov/geo/tiger/TIGER2020/TRACT/tl_2020_48_tract.zip (`GEOID`, 11-digit) |
| 2010 tracts, Harris County | https://www2.census.gov/geo/tiger/TIGER2010/TRACT/2010/tl_2010_48201_tract10.zip (`GEOID10`), used for the claims crosswalk |
| 2020-2010 tract relationship file | https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/tab20_tract20_tract10_natl.txt (pipe-delimited, land-area overlaps) |
| License | U.S. Government work, public domain. |
| Suggested citation | U.S. Census Bureau (2020/2010). *TIGER/Line Shapefiles: Census Tracts* and *2020 Census Tract Relationship Files.* Retrieved [download date] from https://www.census.gov/ |

## 6. U.S. Census Bureau American Community Survey (ACS), table B25003 Tenure (renter extension)

| Item | Value |
|---|---|
| Product | ACS 2020-2024 5-year estimates (vintage 2024), the latest 5-year release on 2026-12-15 (the Census Data API's 2025 `acs5` dataset did not exist yet). Pinned in `src/01_download_acs.py` (`ACS_VINTAGE`); the script prints a notice when a newer vintage appears. |
| Table and fields | B25003 Tenure: `B25003_001E` occupied housing units (= households), `B25003_002E` owner occupied, `B25003_003E` renter occupied, each with its 90% margin of error (`..._001M` etc.) |
| Geography | All 1,115 census tracts in Harris County (state 48, county 201), **2020 tract boundaries**, so the GEOIDs join directly to TIGER/Line 2020 (item 5); plus the county row (`48201`) |
| Retrieval | `python src/01_download_acs.py` -> `data/raw/acs_b25003.csv` (+ `acs_b25003.json`: vintage, table, URL, method, UTC retrieval time; manifest row `acs`). With `CENSUS_API_KEY` set it calls the Census Data API (`https://api.census.gov/data/2024/acs/acs5?get=B25003_001E,...&for=tract:*&in=state:48 county:201`; since 2026 the API refuses requests without a key). Without a key it reads the Census Bureau's table-based summary file for the same table, `https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25003.dat` (pipe-delimited, same published estimates and MOEs). The committed results used the summary file, retrieved 2026-12-15. |
| Annotations | MOE `-555555555` (controlled estimate, no sampling error) is read as 0; other negative codes as missing. None occurred for this table and county. |
| License | U.S. Government work, public domain. |
| Required notice | "This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau." (when the API is used) |
| Suggested citation | U.S. Census Bureau (2026). *American Community Survey 2020-2024 5-Year Estimates, Table B25003: Tenure.* Retrieved [retrieval date] from https://data.census.gov/ |

## Required attribution
Use these credit lines wherever the map, figures or derived tables are shown. They follow the terms recorded above.

| Source | Credit line |
|---|---|
| HCAD parcels and accounts | Parcels: Harris Central Appraisal District (HCAD), October 2026 parcels, tax-year 2026 accounts. Parcel outlines are approximate and not a survey. |
| FEMA NFHL | Flood zones: FEMA National Flood Hazard Layer, Harris County (DFIRM 48201C). |
| FEMA National Risk Index | Flood risk ratings: FEMA National Risk Index v1.20 (December 2025). |
| OpenFEMA NFIP claims | Flood claims: OpenFEMA FIMA NFIP Redacted Claims v3. "This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved from the Agency's website(s)." |
| Census TIGER/Line | Census tracts: U.S. Census Bureau, TIGER/Line Shapefiles 2020. |
| Census ACS | Renter and owner households: U.S. Census Bureau, American Community Survey 2020-2024 5-year estimates, table B25003. This product uses Census Bureau data but is not endorsed or certified by the Census Bureau. |
| Basemap and search (web map only) | OpenFreeMap © OpenMapTiles, data © OpenStreetMap contributors. Search: Photon by komoot (OpenStreetMap data). |
| Libraries (web map only) | MapLibre GL JS and PMTiles, both BSD-3-Clause (notices in `web/vendor/`). |

The project's own code is MIT-licensed (see `LICENSE`). That license does not cover the data above.

## Optional (not yet used)
- USFS Wildfire Risk to Communities
- Microsoft or Overture building footprints

## Web map runtime services (Phase 8)
These services are called by visitors' browsers at run time. They are not used in the analysis. Checked 2026-12-13.

| Service | URL used | Terms | Attribution shown |
|---|---|---|---|
| Basemap: OpenFreeMap, "Positron" style | https://tiles.openfreemap.org/styles/positron | Free, no API key or registration (https://openfreemap.org). Map data © OpenStreetMap contributors (ODbL); OpenMapTiles schema. | "OpenFreeMap © OpenMapTiles Data from OpenStreetMap" (map corner, from the style) |
| Address search: Photon by komoot | https://photon.komoot.io/api/ | Public demo server, fair use: extensive usage is throttled (https://photon.komoot.io). The site queries only when the user presses Search, limited to the Harris County box. Data © OpenStreetMap contributors (ODbL). | "Search: Photon by komoot (OpenStreetMap data)" (About dialog) |

Libraries vendored in `web/vendor/` (no CDN at run time; licenses in `web/vendor/NOTICE.md`):
- MapLibre GL JS 6.22.0 (BSD-3-Clause), from https://unpkg.com/maplibre-gl@6.22.0/dist/
- pmtiles 4.5.0 (BSD-3-Clause), from https://unpkg.com/pmtiles@4.5.0/dist/

Build tool (CI only): tippecanoe 2.79.0 (BSD-2-Clause), built from https://github.com/felt/tippecanoe in `.github/workflows/build-site.yml`.
