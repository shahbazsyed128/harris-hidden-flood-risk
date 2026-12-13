# Phase 6 - sensitivity analysis

> **PROVISIONAL.** FEMA zones come from the development fallback NFHL.

Baseline: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')` -> **254,389** hidden-risk parcels (21.4% of 1,187,482 residential parcels).

Across all 21 variants the count ranges from **19,635** to **966,143** parcels (1.7%-81.4% of residential parcels). Each non-candidate variant changes one parameter of the baseline; 'candidate' rows are combined definitions for the paper.

Columns: pct_* in %, claims_threshold in claims per 1,000 residential parcels (or accounts for option C), last column = share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside the variant's SFHA.

| group | variant | hidden_parcels | pct_of_residential | pct_of_non_sfha | hidden_per_sfha_parcel | pct_change_vs_baseline | claims_threshold | tracts_claims_trigger | tracts_nri_trigger | sfha_parcels | pct_claims_in_non_sfha_dominated_tracts |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | main definition | 254,389 | 21.42 | 23.41 | 2.52 | 0.00 | 203.42 | 255 | 73 | 100,983 | 77.73 |
| claims | claims: top tercile (P66.7) | 311,599 | 26.24 | 28.68 | 3.09 | 22.49 | 158.57 | 339 | 73 | 100,983 | 77.73 |
| claims | claims: top decile (P90) | 151,360 | 12.75 | 13.93 | 1.50 | -40.50 | 453.30 | 102 | 73 | 100,983 | 77.73 |
| claims | claims: since 2000 only | 247,445 | 20.84 | 22.77 | 2.45 | -2.73 | 159.58 | 255 | 73 | 100,983 | 77.73 |
| claims | claims: residential occupancy only | 262,765 | 22.13 | 24.18 | 2.60 | 3.29 | 188.72 | 255 | 73 | 100,983 | 77.73 |
| small tracts | min. parcels: none (option B) | 229,176 | 19.30 | 21.09 | 2.27 | -9.91 | 245.58 | 278 | 73 | 100,983 | 77.73 |
| small tracts | min. parcels: 25 | 250,540 | 21.10 | 23.06 | 2.48 | -1.51 | 205.25 | 258 | 73 | 100,983 | 77.73 |
| small tracts | min. parcels: 100 | 257,310 | 21.67 | 23.68 | 2.55 | 1.15 | 199.41 | 248 | 73 | 100,983 | 77.73 |
| small tracts | density per 1,000 res. accounts (option C) | 264,266 | 22.25 | 24.32 | 2.62 | 3.88 | 190.36 | 255 | 73 | 100,983 | 77.73 |
| NRI | NRI threshold >= Relatively Moderate | 966,143 | 81.36 | 88.92 | 9.57 | 279.79 | 203.42 | 255 | 876 | 100,983 | 77.73 |
| NRI | NRI threshold >= Relatively High (original brief) | 653,283 | 55.01 | 60.13 | 6.47 | 156.80 | 203.42 | 255 | 476 | 100,983 | 77.73 |
| NRI | inland NRI rating only (no coastal) | 254,389 | 21.42 | 23.41 | 2.52 | 0.00 | 203.42 | 255 | 73 | 100,983 | 77.73 |
| triggers | claims trigger only (no NRI) | 164,082 | 13.82 | 15.10 | 1.62 | -35.50 | 203.42 | 255 | 0 | 100,983 | 77.73 |
| triggers | NRI trigger only (no claims) | 109,942 | 9.26 | 10.12 | 1.09 | -56.78 |  | 0 | 73 | 100,983 | 77.73 |
| triggers | both triggers required (claims P75 AND NRI Very High) | 19,635 | 1.65 | 1.81 | 0.19 | -92.28 | 203.42 | 255 | 73 | 100,983 | 77.73 |
| triggers | both triggers, NRI >= Relatively High | 102,016 | 8.59 | 9.39 | 1.01 | -59.90 | 203.42 | 255 | 476 | 100,983 | 77.73 |
| SFHA | SFHA by area overlap >= 50% | 254,142 | 21.40 | 23.40 | 2.50 | -0.10 | 203.42 | 255 | 73 | 101,472 | 77.72 |
| SFHA | SFHA by area overlap >= 1% (any) | 240,860 | 20.28 | 22.79 | 1.84 | -5.32 | 203.42 | 255 | 73 | 130,775 | 74.64 |
| SFHA | SFHA by area overlap >= 75% | 256,482 | 21.60 | 23.52 | 2.65 | 0.82 | 203.42 | 255 | 73 | 96,883 | 77.79 |
| candidate | claims P90 only (no NRI) | 52,116 | 4.39 | 4.80 | 0.52 | -79.51 | 453.30 | 102 | 0 | 100,983 | 77.73 |
| candidate | original brief + area overlap >= 1% | 629,128 | 52.98 | 59.54 | 4.81 | 147.31 | 203.42 | 255 | 476 | 130,775 | 74.64 |

## Exact rules

- **main definition**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims: top tercile (P66.7)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P66.6667 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims: top decile (P90)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims: since 2000 only**: `NOT (class_point == SFHA_100YR) AND (claims_2000p_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims: residential occupancy only**: `NOT (class_point == SFHA_100YR) AND (res_claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **min. parcels: none (option B)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 1 res. parcels OR nri_flood_rating >= 'Very High')`
- **min. parcels: 25**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 25 res. parcels OR nri_flood_rating >= 'Very High')`
- **min. parcels: 100**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 100 res. parcels OR nri_flood_rating >= 'Very High')`
- **density per 1,000 res. accounts (option C)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k_acct >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **NRI threshold >= Relatively Moderate**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively Moderate')`
- **NRI threshold >= Relatively High (original brief)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **inland NRI rating only (no coastal)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR IFLD_RISKR >= 'Very High')`
- **claims trigger only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **NRI trigger only (no claims)**: `NOT (class_point == SFHA_100YR) AND (nri_flood_rating >= 'Very High')`
- **both triggers required (claims P75 AND NRI Very High)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Very High')`
- **both triggers, NRI >= Relatively High**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Relatively High')`
- **SFHA by area overlap >= 50%**: `NOT (class_overlap50 == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **SFHA by area overlap >= 1% (any)**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **SFHA by area overlap >= 75%**: `NOT (sfha_share >= 75%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims P90 only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels)`
- **original brief + area overlap >= 1%**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`

