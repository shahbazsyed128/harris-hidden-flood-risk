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
| Account table | https://download.hcad.org/data/CAMA/2026/Real_acct_owner.zip (contains `real_acct.txt`; tax year 2026, certified). This URL is not dated: HCAD replaces the file from time to time. The published results use the version with Last-Modified 2026-12-13 (212,711,829 bytes, SHA-256 `9703b77b16e63213ff1e67b27b6265714b13f49492a89afd56bd80048786211a`), retrieved 2026-12-16 (the code lookups of the same date: SHA-256 `492afd15bdfff9f03dc701fb55f68aaafd9b7e111c059b971a0d2047cfe15744`). A later download can change a few state classes and so a few counts; compare the checksums in `data/download_manifest.csv`. |
| Code lookups | https://download.hcad.org/data/CAMA/2026/Code_description_real.zip (contains the state class descriptions) |
| Field documentation | https://hcad.org/assets/uploads/pdf/resources/2026/GIS-ReadMeV3.pdf |
| Format | The Oct 2026 snapshot is a **File Geodatabase** (`Parcels.gdb`, layer `Parcels`, 1,546,850 MultiPolygon Z features), not the shapefile that the ReadMe describes |
| Key fields | Parcels: **`HCAD_NUM_1`** (account; named `HCAD_NUM` in the ReadMe), `LOWPARCELID`, `Stacked` (float 0/1). `real_acct.txt`: `acct`, `state_class`. Join: `LOWPARCELID` = `acct` matches 100% of polygons; `HCAD_NUM_1` = `acct` matches 99.3% (10,793 nulls). Values are 13 digits; trim whitespace before joining. |
| Native CRS | NAD83 Texas State Plane South Central, US ft (EPSG:2278) |
| License / terms | **No open license is published.** Disclaimer: https://hcad.org/hcad-help/hcad-disclaimer/ . The GIS ReadMe says the data are "for informational purposes and may not have been prepared for or be suitable for legal, engineering, or surveying purposes. It does not represent an on-the-ground survey and only represents the approximate location of property boundaries." This project redistributes only **derived** attributes (flood class, tract metrics) and never owner names. |
| Permission inquiry | On 2026-12-16 the author asked HCAD's Open Records department whether HCAD objects to showing parcel outlines, shaded by a derived flood-risk class, on this web map and in the Zenodo archive (HCAD request ID 200037182). On 2026-12-17 the department replied that it only provides access to records and does not answer questions, and referred general inquiries to the HCAD Help Center. The reply neither granted permission nor objected. The same question goes next to the Help Center (Help@hcad.org); its answer will be recorded here. If HCAD objects, the map will fall back to tract-level shading. |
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
| Layer / fields | `S_FLD_HAZ_AR`: `FLD_ZONE`, `ZONE_SUBTY`, `SFHA_TF`; `S_FIRM_PAN`: `FIRM_PAN`, `EFF_DATE` (panel effective dates, used by `10_facts.py` and the pre-Harvey-panels variant of the Harvey validation) |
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
| Key fields | `state`, `countyCode`, `censusGeoid` (12-digit **block group**; tract = first 11 digits), `yearOfLoss`, `dateOfLoss`, `buildingDamageAmount`, `amountPaidOnBuildingClaim`, `occupancyType`, `latitude`/`longitude` (rounded to 0.1°); for the Harvey validation also `floodEvent` ("Name given to a flooding catastrophe"), `floodZoneCurrent` ("Flood zone derived from the FIRM where the insured property is currently located") and `ratedFloodZone` ("FIRM used to rate the insured property"), definitions quoted from the data page |
| Vintage caveat | The census vintage of `censusGeoid` is not documented, and the IDs are a mix of 2010 and 2020 vintages. Phase 4 assigns claims to 2020 tracts using the Census relationship file (item 5). |
| Required notice | "This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved from the Agency's website(s)." |
| Suggested citation | Federal Emergency Management Agency (2026). *OpenFEMA Dataset: FIMA NFIP Redacted Claims - v3.* Retrieved [download date/time] from https://www.fema.gov/api/open/v3/NfipClaims |

### 4b. OpenFEMA NFIP Redacted Policies, v3 (`NfipPolicies`), optional

| Item | Value |
|---|---|
| Data page | https://www.fema.gov/openfema-data-page/nfip-redacted-policies-v3 (catalogue: dataset `NfipPolicies`, version 3) |
| File used | https://www.fema.gov/about/reports-and-data/openfema/v3/NfipPoliciesV3.parquet (all US, 2.5 GB, 74.8 million records; filtered locally to `censusGeoid` starting 48201 and `propertyState` TX: 4,952,201 records, effective 2009-01-01 onward) |
| Fields used | `censusGeoid` (block group), `policyEffectiveDate`, `policyTerminationDate`, `policyCount` ("Insured units in an active status"), `floodZoneCurrent`, `occupancyType`; definitions from the OpenFEMA field list (`OpenFemaDataSetFields`, dataset `NfipPolicies`, version 3) |
| Use | `src/06_policies.py` only: insurance take-up and Harvey claims per policy in force |
| Required notice | Same OpenFEMA notice as item 4. |
| Suggested citation | Federal Emergency Management Agency (2026). *OpenFEMA Dataset: FIMA NFIP Redacted Policies - v3.* Retrieved [download date/time] from https://www.fema.gov/about/reports-and-data/openfema/v3/NfipPoliciesV3.parquet |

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

## 7. Phase 9 (optional model) predictors: USGS 3DEP DEM, USGS NHD, NLCD 2021 impervious
Downloaded with `python src/01_download.py --only dem nhd nlcd` (not part of the default download). URLs checked and files downloaded 2026-12-15; sizes and SHA-256 in `data/download_manifest.csv`.

| Item | Value |
|---|---|
| Elevation | USGS 3D Elevation Program (3DEP), 1 arc-second (~30 m) DEM, GeoTIFF, NAD83 / NAVD88 metres. Four 1°×1° tiles covering Harris County: `https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/historical/{n30w095,n30w096,n31w095,n31w096}/USGS_1_{tile}_20260623.tif`. The dated `historical/` copies are fixed; the `current/` copies are replaced in place. Found through the TNM Access API (https://tnmaccess.nationalmap.gov/api/v1/products). |
| Hydrography | USGS National Hydrography Dataset (NHD), high resolution, HU4 1204 *Galveston Bay-San Jacinto*, File Geodatabase: https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHD/HU4/GDB/NHD_H_1204_HU4_GDB.zip . Layers used: `NHDFlowline` (`ftype` 460 StreamRiver, 558 ArtificialPath, 336 CanalDitch, 468 Drainageway, 334 Connector) and `WBDHU4` (to check coverage: HU4 1204 covers 99.9999% of the county's tract area). The NHD is no longer updated by USGS; this is its final edition. |
| Impervious surface | MRLC National Land Cover Database (NLCD) 2021, percent developed imperviousness (0-100), 30 m, CONUS Albers (EPSG:5070). Harris County window cut on the native grid by the MRLC WCS 2.0.1 service: `https://www.mrlc.gov/geoserver/ows?service=WCS&version=2.0.1&request=GetCoverage&coverageId=mrlc_download__NLCD_2021_Impervious_L48&subset=X(-2985,114615)&subset=Y(705375,795255)&format=image/geotiff` (3,920 × 2,996 cells). Product page: https://www.mrlc.gov/data |
| License | All three are U.S. Government works, public domain. |
| Suggested citations | U.S. Geological Survey (2026). *1 Arc-second Digital Elevation Models (DEMs), USGS National Map 3DEP.* Retrieved 2026-12-15 from https://apps.nationalmap.gov/downloader/ · U.S. Geological Survey (2023). *National Hydrography Dataset (NHD), HU4 1204, File Geodatabase.* Retrieved 2026-12-15 from https://www.usgs.gov/national-hydrography · Dewitz, J. (2023). *National Land Cover Database (NLCD) 2021 Products* (ver. 2.0, June 2026). U.S. Geological Survey data release, https://doi.org/10.5066/P9JZ7AO3 (DOI checked 2026-12-15). Retrieved 2026-12-15 via the MRLC WCS (the service does not state which release version it serves). |

## 8. Copernicus EMS Rapid Mapping, activation EMSR229 (Hurricane Harvey), Harvey validation

| Item | Value |
|---|---|
| Activation page | https://mapping.emergency.copernicus.eu/activations/EMSR229 |
| File used | https://cems-mapping-website.s3.eu-west-1.amazonaws.com/static/activations/EMSR229/EMSR229_01HOUSTON_01DELINEATION_MAP_v2_vector.zip (AOI01 Houston, delineation map v2; 8.1 MB; checksum in the manifest) |
| Layers / fields | `crisis_information_poly` (`interpret` = "Flooded Area", `src_date` 2017-08-28, `src_info` "Cosmo-Skymed 100 m", `ext_scale` 50k); `general_information_poly` (`reliabilit` = "Missing data" void areas, satellite footprint) |
| Use | Parcel-level, claims-independent check in `src/06_validation_harvey.py` (parcel interior point inside the flooded polygons, or within 100 m). |
| Limits | Radar at 100 m detects open water and misses most flooding between buildings and under trees; treat as a conservative extent. |
| License | Copernicus EMS products are free and open under the Copernicus data policy (EU Delegated Regulation 1159/2013): reproduction, distribution and adaptation allowed, with the source acknowledged. |
| Suggested citation | Copernicus Emergency Management Service (© 2017 European Union), EMSR229: Hurricane Harvey, AOI01 Houston, Delineation Map v2. Retrieved [download date] from https://mapping.emergency.copernicus.eu/activations/EMSR229 |

## 9. USGS Harvey flood-inundation mapping and STN high-water marks, Harvey validation

| Item | Value |
|---|---|
| Data release | Watson, K.M., Harwell, G.R., Wallace, D.S., Welborn, T.L., Stengel, V.G., and McDowell, J.S. (2018). *Characterization of peak streamflows and flood inundation of selected areas in southeastern Texas and southwestern Louisiana from the August and September 2017 flood resulting from Hurricane Harvey* (data release). U.S. Geological Survey, https://doi.org/10.5066/F7VH5N3N |
| File used | San Jacinto River basin child item (ScienceBase 5aa023ebe4b0b1c392e6881b): https://www.sciencebase.gov/catalog/file/get/5aa023ebe4b0b1c392e6881b?f=__disk__c4%2F79%2Fd2%2Fc479d287669e38d030391d37e680c8f1298ebd0f (`San_Jacinto.zip`, 5.2 MB; checksum in the manifest) |
| Layers / fields | `sj_final.shp`: one dissolved inundation polygon (`gridcode` = 1), "Areas within this polygon layer were inundated with water" (metadata), made from the HWM height above ground added to the DEM land surface; `sj_bndy.shp`: the mapped boundary; NAD83(2011) / Texas Centric Albers Equal Area. Time period of content 2017-08-25 to 2017-09-01. Bounding box 29.855-30.624 N, so north Harris only. |
| High-water marks | USGS Short-Term Network (STN), Harvey event 180, Harris County: https://api.waterdata.usgs.gov/stnservices/hwms/filteredhwms/?event=180&states=TX&county=Harris%20County&format=json (`stn_hwms_harvey_harris.json`, 586 marks; fields used `latitude`, `longitude`, `event_id`, `county_name`; `hwm_quality_name` reported). The API returns the current database state, so the file checksum in the manifest pins the copy used. |
| Use | `src/06_validation_harvey.py`: share of residential parcels (interior point) inside `sj_final` among parcels inside `sj_bndy`; share within 250 m (500 m) of a high-water mark, county-wide. |
| Limits | The polygon interpolates between marks along the mapped streams (San Jacinto forks, Cypress, Spring, Luce and other creeks, Lake Houston). High-water marks are placed where flooding left surveyable evidence, not at random. |
| License | U.S. Government work (public domain). Metadata access and use constraints: none, with the standard USGS no-warranty statement. |
| Suggested citation | as under Data release; STN: U.S. Geological Survey (2026). *Short-Term Network (STN) high-water marks, Hurricane Harvey (event 180), Harris County, Texas.* Retrieved [download date] from https://api.waterdata.usgs.gov/stnservices/ |

Reviewed and not used for the validation: modeled Harvey depth grids, including the 3 m PRIMo hindcast for Harris County
(doi:10.7280/D1NX1W), whose forecasts were evaluated against FEMA damage claims (Schubert et al. 2022,
doi:10.1029/2021WR031279), so it is not fully independent of the claims record.

## 10. Harris County Flood Control District (HCFCD) buyout lots (optional, `src/06_buyouts.py`)

| Item | Value |
|---|---|
| Layer | HCFCD right-of-way, ArcGIS FeatureServer: https://services2.arcgis.com/nLl0k0Mja5hnSeSl/arcgis/rest/services/HCFCD_All_ROW/FeatureServer/0 (EPSG:3857, max 2,000 records per request) |
| Query | `where=PROGRAM LIKE 'BUYOUT%'`, `outFields=OBJECTID,PROGRAM,TAXIDNO,DATE_EXE,ACQUIRED,HISTORICAL`, ordered by `OBJECTID`, `outSR=4326`, GeoJSON, paged 1,000 at a time (`hcfcd_buyout_lots.geojson`, 4,559 lots on 2026-12-16; checksum in the manifest, since the service is live) |
| Fields used | `TAXIDNO` (13-digit HCAD account of the lot; present on 4,554 lots), `DATE_EXE` (date the deed was executed, epoch ms), `PROGRAM` (buyout program: HMGP, District, CDBG, TSA District, PDM, FMAP, SRL, COE), lot outline |
| Fields not requested | The layer also holds `GRANTOR` (seller), `GRANTEE`, `LEGAL_DESC`, deed and clerk file references and editor names. They are personal or not needed and are never downloaded. The separate HCFCD Voluntary Buyout Assistance Program layer contains applicant data and is not used. |
| Use | Match lots to residential parcels by account and by interior point; rerun the main rule and the Harvey denominators without them. Only counts are published. |
| License | None stated by HCFCD (publicly accessible service). Used with the project owner's approval for identification only; not redistributed. |
| Not used | OpenFEMA "HMA Mitigated Properties" (retired); its replacement `HmaSubapplicationsProjectSiteInventories` gives ZIP codes only. |
| Suggested citation | Harris County Flood Control District. *HCFCD_All_ROW* (right-of-way, buyout lots). Retrieved [download date] from https://services2.arcgis.com/nLl0k0Mja5hnSeSl/arcgis/rest/services/HCFCD_All_ROW/FeatureServer/0 |

## 11. Addicks and Barker reservoirs (optional, `src/06_reservoirs.py`, Copernicus check)

| Item | Value |
|---|---|
| Layers | HCFCD `HCFCD_FWS_Boundary` layer 1 (`GovernmentOwnedLand`, fields `OBJECTID,NAME`): https://services2.arcgis.com/nLl0k0Mja5hnSeSl/arcgis/rest/services/HCFCD_FWS_Boundary/FeatureServer/1. USACE Galveston District "BBTRS - Buffalo Bayou and Tributaries Resiliency Study - Study Area (20200820)", layers 5 (Addicks watershed) and 4 (Barker watershed): https://services5.arcgis.com/1Q69X8bhNiDzwAVJ/arcgis/rest/services/BBTRS_Study_Area_Map/FeatureServer |
| Gauges | USGS NWIS instantaneous values, 26 Aug-10 Sep 2017: 08073000 "Addicks Res nr Addicks, TX" and 08072500 "Barker Res nr Addicks, TX" (reservoir elevation, ft NAVD88), https://waterservices.usgs.gov/nwis/iv/ |
| Use | Harvey pools approximated as DEM cells at or below each gauge's peak, inside the reservoir watershed and connected to the government-owned land; parcels inside the Copernicus extent are tested against the pools. Only counts are published. |
| License | USGS and USACE: U.S. Government works (public domain). HCFCD: none stated (publicly accessible service). Not redistributed. |
| Suggested citation | U.S. Geological Survey. National Water Information System, sites 08073000 and 08072500. Retrieved [download date] from https://waterservices.usgs.gov/nwis/iv/ |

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
| Copernicus EMS (Harvey validation only) | Harvey flood extent: Copernicus Emergency Management Service (© 2017 European Union), EMSR229. |
| HCFCD (buyout check only) | Buyout lots: Harris County Flood Control District right-of-way layer. |
| Reservoir check (supplement only) | Addicks and Barker reservoirs: HCFCD government-owned land; USACE Galveston District watersheds; USGS gauges 08073000 and 08072500. |
| USGS Harvey data (Harvey validation only) | Harvey inundation and high-water marks: U.S. Geological Survey (doi:10.5066/F7VH5N3N; Short-Term Network). |
| USGS 3DEP, NHD; NLCD (model estimate only) | Model predictors: USGS 3DEP 1 arc-second DEM; USGS National Hydrography Dataset; NLCD 2021 percent impervious (MRLC). |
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
