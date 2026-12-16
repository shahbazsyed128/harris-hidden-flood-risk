# Phase 6 - sensitivity analysis

Baseline: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')` -> **256,821** hidden-risk parcels (21.6% of 1,187,482 residential parcels).

Across all 21 variants the count ranges from **19,642** to **969,860** parcels (1.7%-81.7% of residential parcels). Each non-candidate variant changes one parameter of the baseline; 'candidate' rows are combined definitions for the paper.

Columns: pct_* in %, claims_threshold in claims per 1,000 residential parcels (or accounts for option C), last column = share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside the variant's SFHA.

| group | variant | hidden_parcels | pct_of_residential | pct_of_non_sfha | hidden_per_sfha_parcel | pct_change_vs_baseline | claims_threshold | tracts_claims_trigger | tracts_nri_trigger | sfha_parcels | pct_claims_in_non_sfha_dominated_tracts |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | main definition | 256,821 | 21.63 | 23.56 | 2.64 | 0.00 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| claims | claims: top tercile (P66.7) | 314,036 | 26.45 | 28.80 | 3.23 | 22.28 | 158.57 | 339 | 73 | 97,259 | 77.73 |
| claims | claims: top decile (P90) | 153,786 | 12.95 | 14.11 | 1.58 | -40.12 | 453.30 | 102 | 73 | 97,259 | 77.73 |
| claims | claims: since 2000 only | 249,884 | 21.04 | 22.92 | 2.57 | -2.70 | 159.58 | 255 | 73 | 97,259 | 77.73 |
| claims | claims: residential occupancy only | 265,197 | 22.33 | 24.33 | 2.73 | 3.26 | 188.72 | 255 | 73 | 97,259 | 77.73 |
| small tracts | min. parcels: none (option B) | 231,608 | 19.50 | 21.24 | 2.38 | -9.82 | 245.58 | 278 | 73 | 97,259 | 77.73 |
| small tracts | min. parcels: 25 | 252,973 | 21.30 | 23.20 | 2.60 | -1.50 | 205.25 | 258 | 73 | 97,259 | 77.73 |
| small tracts | min. parcels: 100 | 259,740 | 21.87 | 23.82 | 2.67 | 1.14 | 199.41 | 248 | 73 | 97,259 | 77.73 |
| small tracts | density per 1,000 res. accounts (option C) | 266,698 | 22.46 | 24.46 | 2.74 | 3.85 | 190.36 | 255 | 73 | 97,259 | 77.73 |
| NRI | NRI threshold >= Relatively Moderate | 969,860 | 81.67 | 88.96 | 9.97 | 277.64 | 203.42 | 255 | 876 | 97,259 | 77.73 |
| NRI | NRI threshold >= Relatively High (initial threshold) | 655,719 | 55.22 | 60.15 | 6.74 | 155.32 | 203.42 | 255 | 476 | 97,259 | 77.73 |
| NRI | inland NRI rating only (no coastal) | 256,821 | 21.63 | 23.56 | 2.64 | 0.00 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| triggers | claims trigger only (no NRI) | 164,104 | 13.82 | 15.05 | 1.69 | -36.10 | 203.42 | 255 | 0 | 97,259 | 77.73 |
| triggers | NRI trigger only (no claims) | 112,359 | 9.46 | 10.31 | 1.16 | -56.25 |  | 0 | 73 | 97,259 | 77.73 |
| triggers | both triggers required (claims P75 AND NRI Very High) | 19,642 | 1.65 | 1.80 | 0.20 | -92.35 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| triggers | both triggers, NRI >= Relatively High | 102,041 | 8.59 | 9.36 | 1.05 | -60.27 | 203.42 | 255 | 476 | 97,259 | 77.73 |
| SFHA | SFHA by area overlap >= 50% | 256,552 | 21.60 | 23.54 | 2.62 | -0.10 | 203.42 | 255 | 73 | 97,759 | 77.72 |
| SFHA | SFHA by area overlap >= 1% (any) | 243,262 | 20.49 | 22.93 | 1.92 | -5.28 | 203.42 | 255 | 73 | 126,464 | 74.79 |
| SFHA | SFHA by area overlap >= 75% | 258,887 | 21.80 | 23.66 | 2.78 | 0.80 | 203.42 | 255 | 73 | 93,191 | 77.79 |
| candidate | claims P90 only (no NRI) | 52,129 | 4.39 | 4.78 | 0.54 | -79.70 | 453.30 | 102 | 0 | 97,259 | 77.73 |
| candidate | initial NRI threshold (>= Relatively High) + area overlap >= 1% | 632,162 | 53.24 | 59.58 | 5.00 | 146.15 | 203.42 | 255 | 476 | 126,464 | 74.79 |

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
- **NRI threshold >= Relatively High (initial threshold)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **inland NRI rating only (no coastal)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR IFLD_RISKR >= 'Very High')`
- **claims trigger only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **NRI trigger only (no claims)**: `NOT (class_point == SFHA_100YR) AND (nri_flood_rating >= 'Very High')`
- **both triggers required (claims P75 AND NRI Very High)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Very High')`
- **both triggers, NRI >= Relatively High**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Relatively High')`
- **SFHA by area overlap >= 50%**: `NOT (class_overlap50 == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **SFHA by area overlap >= 1% (any)**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **SFHA by area overlap >= 75%**: `NOT (sfha_share >= 75%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims P90 only (no NRI)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels)`
- **initial NRI threshold (>= Relatively High) + area overlap >= 1%**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`

