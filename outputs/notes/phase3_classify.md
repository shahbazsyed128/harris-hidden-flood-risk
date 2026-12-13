# Phase 3 - FEMA flood-zone classification of residential parcels

> **PROVISIONAL.** Flood zones come from the development fallback (Esri Living Atlas redistribution (DEV FALLBACK - not for publication)). Re-run Phases 2 (`--only nfhl`) and 3 with the official FEMA NFHL before using these numbers.

NFHL source: Esri Living Atlas redistribution (DEV FALLBACK - not for publication) (9,545 polygons). Parcels: 1,187,482 residential (Phase 2). Hazard polygons were cut into 500 m tiles (46,936 tiles).

## Class rules

- SFHA_100YR: FLD_ZONE in ['A', 'A99', 'AE', 'AH', 'AO', 'AR', 'V', 'VE']
- ZONE_500YR: FLD_ZONE = X and ZONE_SUBTY starting with '0.2 PCT' or '0.2 PERCENT' (case-insensitive)
- MINIMAL: all other zones, or no mapped hazard

Hazard polygons by class: {'ZONE_500YR': 5178, 'SFHA_100YR': 4365, 'MINIMAL': 2}. Overlap between SFHA and 500-year polygons: 0.0000 km2. Overlap among polygons of the same class (summed area minus dissolved area): SFHA -0.0000 km2, 500-year -0.0000 km2. Area shares are capped at 1.

## Parcels per class

| method | class | parcels | pct_parcels | res_accounts | pct_res_accounts |
|---|---|---|---|---|---|
| interior point | SFHA_100YR | 100,983 | 8.5 | 108,760 | 8.69 |
| interior point | ZONE_500YR | 147,914 | 12.46 | 156,163 | 12.47 |
| interior point | MINIMAL | 938,585 | 79.04 | 987,041 | 78.84 |
| area overlap >= 50% | SFHA_100YR | 101,472 | 8.55 | 109,275 | 8.73 |
| area overlap >= 50% | ZONE_500YR | 148,270 | 12.49 | 156,220 | 12.48 |
| area overlap >= 50% | MINIMAL | 937,740 | 78.97 | 986,469 | 78.79 |

## Interior-point vs area-overlap (>= 50%) method

Agreement: **99.65%** of parcels get the same class. Parcels touching the SFHA at all: 134,586; partly inside the SFHA (0 < share < 1): 51,168. Interior points touching more than one class (on a boundary): 0.

| point \ overlap50 | SFHA_100YR | ZONE_500YR | MINIMAL |
|---|---|---|---|
| SFHA_100YR | 100,233 | 636 | 114 |
| ZONE_500YR | 1,151 | 146,101 | 662 |
| MINIMAL | 88 | 1,533 | 936,964 |

## Area-overlap classes at other thresholds

| threshold | SFHA_100YR | ZONE_500YR | MINIMAL |
|---|---|---|---|
| 0.01 | 130,775 | 151,152 | 905,555 |
| 0.1 | 120,396 | 149,718 | 917,368 |
| 0.25 | 110,610 | 148,991 | 927,881 |
| 0.5 | 101,472 | 148,270 | 937,740 |
| 0.75 | 96,883 | 146,595 | 944,004 |

## Parcels by mapped zone (interior-point method)

| class_point | zone_point | ZONE_SUBTY | parcels |
|---|---|---|---|
| MINIMAL | <no mapped hazard> |  | 938,426 |
| ZONE_500YR | X | 0.2 Percent Annual Chance Flood Hazard | 147,914 |
| SFHA_100YR | AE |  | 92,257 |
| SFHA_100YR | AE | Floodway | 4,224 |
| SFHA_100YR | A |  | 1,990 |
| SFHA_100YR | AO |  | 1,752 |
| SFHA_100YR | VE |  | 747 |
| MINIMAL | X | Area With Reduced Flood Risk Due To Levee | 159 |
| SFHA_100YR | VE | Riverine Floodway Shown in Coastal Zone | 13 |

