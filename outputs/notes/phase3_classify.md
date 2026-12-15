# Phase 3 - FEMA flood-zone classification of residential parcels

NFHL source: FEMA MSC NFHL_48201C (official) (10,806 polygons). Parcels: 1,187,482 residential (Phase 2). Hazard polygons were cut into 500 m tiles (70,347 tiles).

## Class rules

- SFHA_100YR: FLD_ZONE in ['A', 'A99', 'AE', 'AH', 'AO', 'AR', 'V', 'VE']
- ZONE_500YR: FLD_ZONE = X and ZONE_SUBTY starting with '0.2 PCT' or '0.2 PERCENT' (case-insensitive)
- MINIMAL: all other zones, or no mapped hazard

Hazard polygons by class: {'ZONE_500YR': 5213, 'SFHA_100YR': 4370, 'MINIMAL': 1223}. Overlap between SFHA and 500-year polygons: 0.0000 km2. Overlap among polygons of the same class (summed area minus dissolved area): SFHA 0.0000 km2, 500-year 0.0000 km2. Area shares are capped at 1.

## Parcels per class

| method | class | parcels | pct_parcels | res_accounts | pct_res_accounts |
|---|---|---|---|---|---|
| interior point | SFHA_100YR | 97,259 | 8.19 | 105,035 | 8.39 |
| interior point | ZONE_500YR | 147,874 | 12.45 | 156,123 | 12.47 |
| interior point | MINIMAL | 942,349 | 79.36 | 990,806 | 79.14 |
| area overlap >= 50% | SFHA_100YR | 97,759 | 8.23 | 105,500 | 8.43 |
| area overlap >= 50% | ZONE_500YR | 148,213 | 12.48 | 156,188 | 12.48 |
| area overlap >= 50% | MINIMAL | 941,510 | 79.29 | 990,276 | 79.1 |

## Interior-point vs area-overlap (>= 50%) method

Agreement: **99.65%** of parcels get the same class. Parcels touching the SFHA at all: 131,057; partly inside the SFHA (0 < share < 1): 51,000. Interior points touching more than one class (on a boundary): 0.

| point \ overlap50 | SFHA_100YR | ZONE_500YR | MINIMAL |
|---|---|---|---|
| SFHA_100YR | 96,527 | 628 | 104 |
| ZONE_500YR | 1,144 | 146,085 | 645 |
| MINIMAL | 88 | 1,500 | 940,761 |

## Area-overlap classes at other thresholds

| threshold | SFHA_100YR | ZONE_500YR | MINIMAL |
|---|---|---|---|
| 0.01 | 126,464 | 151,182 | 909,836 |
| 0.1 | 116,590 | 149,660 | 921,232 |
| 0.25 | 106,845 | 148,893 | 931,744 |
| 0.5 | 97,759 | 148,213 | 941,510 |
| 0.75 | 93,191 | 146,538 | 947,753 |

## Parcels by mapped zone (interior-point method)

| class_point | zone_point | ZONE_SUBTY | parcels |
|---|---|---|---|
| MINIMAL | X | AREA OF MINIMAL FLOOD HAZARD | 934,575 |
| ZONE_500YR | X | 0.2 PCT ANNUAL CHANCE FLOOD HAZARD | 147,874 |
| SFHA_100YR | AE |  | 88,581 |
| SFHA_100YR | AE | FLOODWAY | 4,178 |
| MINIMAL | AREA NOT INCLUDED |  | 3,818 |
| MINIMAL | <no mapped hazard> |  | 3,797 |
| SFHA_100YR | A |  | 1,989 |
| SFHA_100YR | AO |  | 1,755 |
| SFHA_100YR | VE |  | 743 |
| MINIMAL | X | AREA WITH REDUCED FLOOD RISK DUE TO LEVEE | 159 |
| SFHA_100YR | VE | RIVERINE FLOODWAY SHOWN IN COASTAL ZONE | 13 |

