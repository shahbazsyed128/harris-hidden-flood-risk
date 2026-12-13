# Phase 4 - tract-level claims and NRI joined to parcels

> **PROVISIONAL** where FEMA zone classes are used (share of non-SFHA parcels per tract): the NFHL is the development fallback. Claims and NRI metrics do not depend on the NFHL.

## Claims assigned to 2020 tracts

Harris County claims: 170,862. Assigned (sum of allocation weights): 169,941.0 (99.46%). Unassigned: 921. Building payments assigned: $6,796,073,549 of $6,804,530,704 (99.88%).

IDs present in both vintages whose 2010 tract was split or changed (< 95% of its parcels in the same-ID 2020 tract), treated as 2010 and allocated: **119 claims**. This is the main assumption of the crosswalk.

| route | claims |
|---|---|
| ID in both vintages, tract unchanged | 109,209 |
| 2010 ID (allocated) | 49,721 |
| 2020-only ID | 11,011 |
| no censusGeoid | 909 |
| ID not a Harris tract | 12 |

Residential-occupancy claims (codes [1, 2, 3, 11, 12, 13, 14, 15, 16]): 159,715.0 of 169,941.0 assigned.

## Tract metrics (2020 tracts with residential parcels: 1,109 of 1,115)

| metric | count | mean | std | min | 25% | 50% | 75% | 90% | max |
|---|---|---|---|---|---|---|---|---|---|
| claims_all | 1,109.0 | 153.2 | 254.6 | 0.0 | 23.9 | 64.4 | 167.8 | 371.7 | 2,227.0 |
| claims_2000p | 1,109.0 | 114.0 | 185.5 | 0.0 | 18.0 | 49.0 | 124.1 | 282.9 | 1,770.0 |
| claims_all_per1k | 1,109.0 | 350.1 | 1,437.9 | 0.0 | 35.6 | 99.2 | 245.6 | 639.3 | 32,600.0 |
| claims_2000p_per1k | 1,109.0 | 262.0 | 1,251.8 | 0.0 | 27.1 | 73.3 | 170.4 | 451.8 | 30,400.0 |
| bldg_paid_total | 1,109.0 | 6,123,532.3 | 14,800,828.5 | 0.0 | 313,844.2 | 1,371,839.2 | 5,166,101.3 | 15,085,267.4 | 217,241,496.3 |
| bldg_paid_median | 1,099.0 | 28,325.1 | 44,709.4 | 323.1 | 7,857.0 | 15,521.8 | 31,439.4 | 59,396.3 | 500,000.0 |

Claims density quartile cut-points (claims_all_per1k): Q1: 35.6, Q2: 99.2, Q3: 245.6

## NRI flood ratings (tracts)

Tracts without an NRI row: 0.

| rating | Inland (IFLD_RISKR) | Coastal (CFLD_RISKR) | Combined (higher of the two) |
|---|---|---|---|
| Very High | 73 | 0 | 73 |
| Relatively High | 402 | 3 | 404 |
| Relatively Moderate | 400 | 25 | 402 |
| Relatively Low | 219 | 171 | 216 |
| Very Low | 21 | 67 | 20 |
| No Rating | 0 | 849 | 0 |

## Parcels

Residential parcels: 1,187,482; without a 2020 tract: 0. Each parcel carries its tract's claims metrics and NRI ratings (data/processed/parcels_risk.parquet).

