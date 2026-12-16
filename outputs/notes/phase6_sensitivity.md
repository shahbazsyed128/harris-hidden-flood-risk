# Phase 6 - sensitivity analysis

Baseline: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)` -> **164,104** hidden-risk parcels (13.8% of 1,187,482 residential parcels).

Across all 19 variants the count ranges from **19,642** to **969,860** parcels (1.7%-81.7% of residential parcels). Each non-candidate variant changes one parameter of the baseline; 'candidate' rows are combined definitions for the paper.

Columns: pct_* in %, claims_threshold in claims per 1,000 residential parcels (or accounts for option C), last column = share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside the variant's SFHA.

| group | variant | hidden_parcels | pct_of_residential | pct_of_non_sfha | hidden_per_sfha_parcel | pct_change_vs_baseline | claims_threshold | tracts_claims_trigger | tracts_nri_trigger | sfha_parcels | pct_claims_in_non_sfha_dominated_tracts |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | main definition | 164,104 | 13.82 | 15.05 | 1.69 | 0.00 | 203.42 | 255 | 0 | 97,259 | 77.73 |
| claims | claims: top tercile (P66.7) | 232,459 | 19.58 | 21.32 | 2.39 | 41.65 | 158.57 | 339 | 0 | 97,259 | 77.73 |
| claims | claims: top decile (P90) | 52,129 | 4.39 | 4.78 | 0.54 | -68.23 | 453.30 | 102 | 0 | 97,259 | 77.73 |
| claims | claims: since 2000 only | 161,874 | 13.63 | 14.85 | 1.66 | -1.36 | 159.58 | 255 | 0 | 97,259 | 77.73 |
| claims | claims: residential occupancy only | 169,843 | 14.30 | 15.58 | 1.75 | 3.50 | 188.72 | 255 | 0 | 97,259 | 77.73 |
| small tracts | min. parcels: none (option B) | 136,590 | 11.50 | 12.53 | 1.40 | -16.77 | 245.58 | 278 | 0 | 97,259 | 77.73 |
| small tracts | min. parcels: 25 | 160,256 | 13.50 | 14.70 | 1.65 | -2.34 | 205.25 | 258 | 0 | 97,259 | 77.73 |
| small tracts | min. parcels: 100 | 167,023 | 14.07 | 15.32 | 1.72 | 1.78 | 199.41 | 248 | 0 | 97,259 | 77.73 |
| small tracts | density per 1,000 res. accounts (option C) | 173,033 | 14.57 | 15.87 | 1.78 | 5.44 | 190.36 | 255 | 0 | 97,259 | 77.73 |
| NRI | claims OR NRI Very High (definition before December 2026) | 256,821 | 21.63 | 23.56 | 2.64 | 56.50 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| NRI | claims OR NRI >= Relatively High (initial threshold) | 655,719 | 55.22 | 60.15 | 6.74 | 299.58 | 203.42 | 255 | 476 | 97,259 | 77.73 |
| NRI | claims OR NRI >= Relatively Moderate | 969,860 | 81.67 | 88.96 | 9.97 | 491.00 | 203.42 | 255 | 876 | 97,259 | 77.73 |
| NRI | claims OR inland NRI rating Very High (no coastal) | 256,821 | 21.63 | 23.56 | 2.64 | 56.50 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| NRI | NRI Very High only (no claims trigger) | 112,359 | 9.46 | 10.31 | 1.16 | -31.53 |  | 0 | 73 | 97,259 | 77.73 |
| NRI | claims AND NRI Very High (both required) | 19,642 | 1.65 | 1.80 | 0.20 | -88.03 | 203.42 | 255 | 73 | 97,259 | 77.73 |
| SFHA | SFHA by area overlap >= 50% | 163,840 | 13.80 | 15.04 | 1.68 | -0.16 | 203.42 | 255 | 0 | 97,759 | 77.72 |
| SFHA | SFHA by area overlap >= 1% (any) | 152,395 | 12.83 | 14.36 | 1.21 | -7.14 | 203.42 | 255 | 0 | 126,464 | 74.79 |
| SFHA | SFHA by area overlap >= 75% | 165,876 | 13.97 | 15.16 | 1.78 | 1.08 | 203.42 | 255 | 0 | 93,191 | 77.79 |
| candidate | claims OR NRI >= Relatively High + area overlap >= 1% | 632,162 | 53.24 | 59.58 | 5.00 | 285.22 | 203.42 | 255 | 476 | 126,464 | 74.79 |

## Exact rules

- **main definition**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **claims: top tercile (P66.7)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P66.6667 of tracts with >= 50 res. parcels)`
- **claims: top decile (P90)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P90 of tracts with >= 50 res. parcels)`
- **claims: since 2000 only**: `NOT (class_point == SFHA_100YR) AND (claims_2000p_per1k >= P75 of tracts with >= 50 res. parcels)`
- **claims: residential occupancy only**: `NOT (class_point == SFHA_100YR) AND (res_claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **min. parcels: none (option B)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 1 res. parcels)`
- **min. parcels: 25**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 25 res. parcels)`
- **min. parcels: 100**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 100 res. parcels)`
- **density per 1,000 res. accounts (option C)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k_acct >= P75 of tracts with >= 50 res. parcels)`
- **claims OR NRI Very High (definition before December 2026)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`
- **claims OR NRI >= Relatively High (initial threshold)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`
- **claims OR NRI >= Relatively Moderate**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively Moderate')`
- **claims OR inland NRI rating Very High (no coastal)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR IFLD_RISKR >= 'Very High')`
- **NRI Very High only (no claims trigger)**: `NOT (class_point == SFHA_100YR) AND (nri_flood_rating >= 'Very High')`
- **claims AND NRI Very High (both required)**: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels AND nri_flood_rating >= 'Very High')`
- **SFHA by area overlap >= 50%**: `NOT (class_overlap50 == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **SFHA by area overlap >= 1% (any)**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **SFHA by area overlap >= 75%**: `NOT (sfha_share >= 75%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels)`
- **claims OR NRI >= Relatively High + area overlap >= 1%**: `NOT (sfha_share >= 1%) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`

