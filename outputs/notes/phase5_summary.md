# Phase 5 - hidden flood risk outside the floodplain: core results

> **PROVISIONAL.** FEMA zones come from the development fallback NFHL; re-run Phases 2 (`--only nfhl`), 3, 4 and 5 with the official FEMA NFHL before publication.

## Definition (as implemented)

`NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Relatively High')`

- Claims density: `claims_all_per1k` = NFIP claims (all years, allocated to 2020 tracts) per 1,000 residential parcels.
- Threshold: the 75% quantile among tracts with at least 50 residential parcels = **203.4**. Tracts with fewer parcels cannot meet the claims trigger (unstable denominators) but can meet the NRI trigger.
- NRI: `nri_flood_rating` = the higher of the Inland (IFLD_RISKR) and Coastal (CFLD_RISKR) ratings, triggered at 'Relatively High' or 'Very High'.
- SFHA: interior point in FLD_ZONE A, AE, AH, AO, AR, A99, V or VE.

## Headline

| measure | value | note |
|---|---|---|
| Residential parcels (Harris County) | 1,187,482.00 |  |
| Inside SFHA_100YR (interior point) | 100,983.00 | 8.50% of residential parcels |
| Outside SFHA_100YR | 1,086,499.00 | 91.50% |
| HIDDEN_RISK parcels | 653,283.00 | 55.01% of all residential; 60.13% of parcels outside the SFHA |
| HIDDEN_RISK residential accounts (units) | 684,471.00 | of 1,251,964 accounts |
| HIDDEN_RISK parcels per SFHA parcel | 6.47 | ratio |
|   of which in ZONE_500YR | 119,746.00 |  |
|   of which MINIMAL | 533,537.00 |  |
|   triggered by claims only | 62,066.00 |  |
|   triggered by NRI only | 489,201.00 |  |
|   triggered by both | 102,016.00 |  |
| Claims-density threshold (claims per 1,000 res. parcels, P75) | 203.40 | over tracts with >= 50 residential parcels |
| Tracts meeting the claims trigger | 255.00 |  |
| Tracts meeting the NRI trigger | 476.00 |  |
| Share of all Harris NFIP claims in non-SFHA-dominated tracts (%) | 77.73 | 1014 tracts; > 50% of res. parcels outside SFHA |
| Share of Harris NFIP claims on policies rated outside the SFHA (B/C/X) (%) | 53.70 | claim-level, independent of tracts |

## Hidden-risk parcels by trigger and FEMA class

| trigger | class_point | parcels | res_accounts | pct_of_hidden |
|---|---|---|---|---|
| NRI only | MINIMAL | 414,120 | 426,683 | 63.39 |
| NRI only | ZONE_500YR | 75,081 | 77,587 | 11.49 |
| claims + NRI | MINIMAL | 70,569 | 76,605 | 10.80 |
| claims + NRI | ZONE_500YR | 31,447 | 33,516 | 4.81 |
| claims only | MINIMAL | 48,848 | 56,051 | 7.48 |
| claims only | ZONE_500YR | 13,218 | 14,029 | 2.02 |

## NFIP claims by tract type

Shares use all 170,862 Harris County claims (assigned: 169,941).

| tract_type | tracts | res_parcels | claims_all | claims_2000p | bldg_paid_total | pct_of_assigned_claims | pct_of_all_harris_claims | pct_of_claims_2000p |
|---|---|---|---|---|---|---|---|---|
| non-SFHA-dominated (> 50% of res. parcels outside SFHA) | 1,014 | 1,123,475 | 132,804.06 | 97,854.90 | 5,109,277,187.97 | 78.15 | 77.73 | 77.39 |
| SFHA-dominated (>= 50% inside SFHA) | 95 | 64,007 | 37,068.13 | 28,573.14 | 1,681,720,184.72 | 21.81 | 21.69 | 22.60 |
| no residential parcels | 6 | 0 | 68.81 | 20.96 | 5,076,175.92 | 0.04 | 0.04 | 0.02 |

## Claim-level check: rated flood zone of the claimed policy

`ratedFloodZone` is the FIRM zone used to rate the policy at the time, so it reflects the flood map in force then, not today's map.

| rated_group | claims | bldg_paid | claims_2000p | pct_claims | pct_claims_2000p | pct_paid |
|---|---|---|---|---|---|---|
| SFHA (A*, V*) | 75,559 | 3,654,299,667.38 | 57,341.00 | 44.22 | 45.31 | 53.70 |
| missing/other | 3,497 | 24,214,044.03 | 1,019.00 | 2.05 | 0.81 | 0.36 |
| outside SFHA (B, C, X) | 91,761 | 3,125,755,399.66 | 68,184.00 | 53.70 | 53.88 | 45.94 |
| undetermined (D) | 45 | 261,593.34 | 0.00 | 0.03 | 0.00 | 0.00 |

## Reading the results

- 653,283 residential parcels (60.1% of those outside the 100-year floodplain) sit in tracts with a top-quartile claims history or a high NRI flood rating. That is 6.47 hidden-risk parcels for every parcel inside the SFHA.
- 77.7% of all Harris County NFIP claims occurred in tracts where most residential parcels are outside the SFHA, and 53.7% of claims were on policies rated outside the SFHA.
- Tract-level measures describe the neighbourhood, not the individual parcel: a hidden-risk flag means the surrounding tract has a significant flood history or modelled risk, not that the parcel itself has flooded.

