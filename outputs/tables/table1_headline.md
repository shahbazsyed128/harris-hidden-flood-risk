# Table 1. Headline results

*Provisional: development copy of the FEMA NFHL.*

Hidden-risk rule: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`.

| Measure | Value | Note |
|---|---|---|
| Residential parcels (Harris County) | 1,187,482 |  |
| Inside SFHA_100YR (interior point) | 100,983 | 8.50% of residential parcels |
| Outside SFHA_100YR | 1,086,499 | 91.50% |
| HIDDEN_RISK parcels | 254,389 | 21.42% of all residential; 23.41% of parcels outside the SFHA |
| HIDDEN_RISK residential accounts (units) | 273,088 | of 1,251,964 accounts |
| HIDDEN_RISK parcels per SFHA parcel | 2.52 | ratio |
|   of which in ZONE_500YR | 64,689 |  |
|   of which MINIMAL | 189,700 |  |
|   triggered by claims only | 144,447 |  |
|   triggered by NRI only | 90,307 |  |
|   triggered by both | 19,635 |  |
| Claims-density threshold (claims per 1,000 res. parcels, P75) | 203.40 | over tracts with >= 50 residential parcels |
| Tracts meeting the claims trigger | 255 |  |
| Tracts meeting the NRI trigger | 73 |  |
| Share of all Harris NFIP claims in non-SFHA-dominated tracts (%) | 77.73 | 1014 tracts; > 50% of res. parcels outside SFHA |
| Share of Harris NFIP claims on policies rated outside the SFHA (B/C/X) (%) | 53.70 | claim-level, independent of tracts |

