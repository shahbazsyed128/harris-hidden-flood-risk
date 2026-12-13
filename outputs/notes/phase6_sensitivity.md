# Phase 6 - sensitivity analysis

> **PROVISIONAL.** FEMA zones come from the development fallback NFHL.

Baseline: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')` -> **653,283** hidden-risk parcels (55.0% of 1,187,482 residential parcels).

Across all 21 variants the count ranges from **19,635** to **966,143** parcels (1.7%-81.4% of residential parcels). Each non-candidate variant changes one parameter of the baseline; 'candidate' rows are combined definitions for the paper.

Columns: pct_* in %, claims_threshold in claims per 1,000 residential parcels (or accounts for option C), last column = share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside the variant's SFHA.

| group | variant | hidden_parcels | pct_of_residential | pct_of_non_sfha | hidden_per_sfha_parcel | pct_change_vs_baseline | claims_threshold | tracts_claims_trigger | tracts_nri_trigger | sfha_parcels | pct_claims_in_non_sfha_dominated_tracts |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | baseline | 653,283 | 55.01 | 60.13 | 6.47 | 0.00 | 203.42 | 255 | 476 | 100,983 | 77.73 |
| claims | claims: top tercile (P66.7) | 682,417 | 57.47 | 62.81 | 6.76 | 4.46 | 158.57 | 339 | 476 | 100,983 | 77.73 |
| claims | claims: top decile (P90) | 609,810 | 51.35 | 56.13 | 6.04 | -6.65 | 453.30 | 102 | 476 | 100,983 | 77.73 |
| claims | claims: since 2000 only | 649,566 | 54.70 | 59.79 | 6.43 | -0.57 | 159.58 | 255 | 476 | 100,983 | 77.73 |
| claims | claims: residential occupancy only | 655,585 | 55.21 | 60.34 | 6.49 | 0.35 | 188.72 | 255 | 476 | 100,983 | 77.73 |
| small tracts | min. parcels: none (option B) | 641,201 | 54.00 | 59.02 | 6.35 | -1.85 | 245.58 | 278 | 476 | 100,983 | 77.73 |
| small tracts | min. parcels: 25 | 649,536 | 54.70 | 59.78 | 6.43 | -0.57 | 205.25 | 258 | 476 | 100,983 | 77.73 |
| small tracts | min. parcels: 100 | 655,520 | 55.20 | 60.33 | 6.49 | 0.34 | 199.41 | 248 | 476 | 100,983 | 77.73 |
| small tracts | density per 1,000 res. accounts (option C) | 657,536 | 55.37 | 60.52 | 6.51 | 0.65 | 190.36 | 255 | 476 | 100,983 | 77.73 |
| NRI | NRI threshold >= Relatively Moderate | 966,143 | 81.36 | 88.92 | 9.57 | 47.89 | 203.42 | 255 | 876 | 100,983 | 77.73 |
| NRI | NRI threshold = Very High (claims P75 OR NRI Very High) | 254,389 | 21.42 | 23.41 | 2.52 | -61.06 | 203.42 | 255 | 73 | 100,983 | 77.73 |
| NRI | inland NRI rating only (no coastal) | 653,283 | 55.01 | 60.13 | 6.47 | 0.00 | 203.42 | 255 | 474 | 100,983 | 77.73 |
| triggers | claims trigger only (no NRI) | 164,082 | 13.82 | 15.10 | 1.62 | -74.88 | 203.42 | 255 | 0 | 100,983 | 77.73 |
| triggers | NRI trigger only (no claims) | 591,217 | 49.79 | 54.41 | 5.85 | -9.50 |  | 0 | 476 | 100,983 | 77.73 |
| triggers | both triggers required (claims P75 AND NRI >= Rel. High) | 102,016 | 8.59 | 9.39 | 1.01 | -84.38 | 203.42 | 255 | 476 | 100,983 | 77.73 |
| SFHA | SFHA by area overlap >= 50% | 652,874 | 54.98 | 60.12 | 6.43 | -0.06 | 203.42 | 255 | 476 | 101,472 | 77.72 |
| SFHA | SFHA by area overlap >= 1% (any) | 629,128 | 52.98 | 59.54 | 4.81 | -3.70 | 203.42 | 255 | 476 | 130,775 | 74.64 |
| SFHA | SFHA by area overlap >= 75% | 656,580 | 55.29 | 60.20 | 6.78 | 0.50 | 203.42 | 255 | 476 | 96,883 | 77.79 |
| candidate | claims P90 OR NRI Very High | 151,360 | 12.75 | 13.93 | 1.50 | -76.83 | 453.30 | 102 | 73 | 100,983 | 77.73 |
| candidate | claims P90 only (no NRI) | 52,116 | 4.39 | 4.80 | 0.52 | -92.02 | 453.30 | 102 | 0 | 100,983 | 77.73 |
| candidate | claims P75 AND NRI Very High | 19,635 | 1.65 | 1.81 | 0.19 | -96.99 | 203.42 | 255 | 73 | 100,983 | 77.73 |

## Exact rules

- **baseline**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims: top tercile (P66.7)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P66.6667 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims: top decile (P90)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims: since 2000 only**: `NOT (class_point == SFHA_100YR) AND (claims_2000p_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims: residential occupancy only**: `NOT (class_point == SFHA_100YR) AND (res_claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **min. parcels: none (option B)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 1 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **min. parcels: 25**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 25 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **min. parcels: 100**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 100 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **density per 1,000 res. accounts (option C)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k_acct >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **NRI threshold >= Relatively Moderate**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively Moderate')`
- **NRI threshold = Very High (claims P75 OR NRI Very High)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **inland NRI rating only (no coastal)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR IFLD_RISKR >= 'Relatively High')`
- **claims trigger only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **NRI trigger only (no claims)**: `NOT (class_point == SFHA_100YR) AND (nri_flood_rating >= 'Relatively High')`
- **both triggers required (claims P75 AND NRI >= Rel. High)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Relatively High')`
- **SFHA by area overlap >= 50%**: `NOT (class_overlap50 == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **SFHA by area overlap >= 1% (any)**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **SFHA by area overlap >= 75%**: `NOT (sfha_share >= 75%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims P90 OR NRI Very High**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims P90 only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels)`
- **claims P75 AND NRI Very High**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Very High')`

