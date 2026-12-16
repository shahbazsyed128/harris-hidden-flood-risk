# Renter exposure in hidden-risk tracts

ACS: ACS 2020-2024 5-year, table B25003 (tenure), 2020 census tracts, Harris County, TX; retrieved 2026-12-15T06:14:13+00:00 via ACS table-based summary file (https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25003.dat).

**Headline (main definition):** 26.4% of Harris County renter households live in hidden-risk tracts, vs 27.5% of owner households (26.4% ±0.4 vs 27.5% ±0.3; ratio 0.96 ±0.02).

- Hidden-risk tracts: 283 of 1,115; renter households there: 210,225 (±3,832), owner households: 264,865 (±3,709).
- Renter share of households: 44.2% in hidden-risk tracts, 45.7% in all other tracts.
- County totals: 795,727 renter and 961,437 owner households (published county row (tract estimates sum to it exactly)).
- Ratio range across all 21 definition variants: 0.62 to 1.20.

## Join

1,115 of 1,115 TIGER 2020 tracts joined to an ACS row (ACS rows: 1,115). ACS tracts without a TIGER tract: none. TIGER tracts without ACS data: none.

## Reliability

- renter_share MOE: Census proportion formula; CV = (MOE / 1.645) / share. Low reliability: CV > 30% or a zero renter share (CV undefined).
- Low-reliability tracts: 200 of 1115 (48 of the 283 hidden-risk tracts, holding 11,077 renter households). Tracts with no occupied housing units (not rated): ['48201324102', '48201340201', '48201343601', '48201980100', '48201980400']. Median CV of renter_share: 15.7%.
- County-level shares sum many tracts, so their MOEs are small even when single tracts are unreliable.

## Interpretation

Tract-level (ecological) result: it says where renter and owner households live relative to hidden-risk tracts. It does not say that any individual renter or renter-occupied home is at risk. ACS tenure is not available by parcel, and all households of a hidden-risk tract are counted, including any inside the SFHA.

## Table 4

ACS 2020-2024 5-year, table B25003. Hidden-risk tract: a 2020 tract containing at least one hidden-risk residential parcel under the given definition. % of county renters (owners) = renter (owner) households in hidden-risk tracts / all renter (owner) households in the county. Ratio = % of renters / % of owners (> 1: renters over-represented). ± = 90% margin of error (ACS approximation formulas). Last column: the same ratio for tracts where >= 50% of residential parcels are hidden risk.

| Definition variant | Hidden-risk tracts | Renter households | Owner households | % of county renters | % of county owners | Ratio | Majority tracts: ratio |
|---|---|---|---|---|---|---|---|
| main definition | 283 | 210,225 (±3,832) | 264,865 (±3,709) | 26.4 (±0.4) | 27.5 (±0.3) | 0.96 (±0.02) | 0.94 (231 tracts) |
| claims: top tercile (P66.7) | 356 | 257,976 (±4,249) | 320,268 (±4,069) | 32.4 (±0.5) | 33.3 (±0.4) | 0.97 (±0.02) | 0.96 (299 tracts) |
| claims: top decile (P90) | 145 | 104,505 (±2,873) | 162,686 (±2,951) | 13.1 (±0.3) | 16.9 (±0.3) | 0.78 (±0.02) | 0.74 (108 tracts) |
| claims: since 2000 only | 281 | 205,138 (±3,786) | 260,630 (±3,668) | 25.8 (±0.4) | 27.1 (±0.3) | 0.95 (±0.02) | 0.93 (228 tracts) |
| claims: residential occupancy only | 284 | 202,770 (±3,815) | 272,228 (±3,754) | 25.5 (±0.4) | 28.3 (±0.3) | 0.90 (±0.02) | 0.87 (230 tracts) |
| min. parcels: none (option B) | 301 | 242,249 (±4,050) | 244,081 (±3,624) | 30.4 (±0.4) | 25.4 (±0.3) | 1.20 (±0.02) | 1.21 (249 tracts) |
| min. parcels: 25 | 285 | 216,531 (±3,864) | 262,716 (±3,729) | 27.2 (±0.4) | 27.3 (±0.3) | 1.00 (±0.02) | 0.98 (232 tracts) |
| min. parcels: 100 | 278 | 199,860 (±3,791) | 266,906 (±3,712) | 25.1 (±0.4) | 27.8 (±0.3) | 0.90 (±0.02) | 0.90 (228 tracts) |
| density per 1,000 res. accounts (option C) | 283 | 200,899 (±3,805) | 269,958 (±3,741) | 25.2 (±0.4) | 28.1 (±0.3) | 0.90 (±0.02) | 0.88 (230 tracts) |
| NRI threshold >= Relatively Moderate | 884 | 633,776 (±6,720) | 860,253 (±6,960) | 79.6 (±0.5) | 89.5 (±0.3) | 0.89 (±0.01) | 0.87 (814 tracts) |
| NRI threshold >= Relatively High (initial threshold) | 579 | 425,954 (±5,596) | 605,949 (±5,885) | 53.5 (±0.5) | 63.0 (±0.4) | 0.85 (±0.01) | 0.82 (517 tracts) |
| inland NRI rating only (no coastal) | 283 | 210,225 (±3,832) | 264,865 (±3,709) | 26.4 (±0.4) | 27.5 (±0.3) | 0.96 (±0.02) | 0.94 (231 tracts) |
| claims trigger only (no NRI) | 243 | 174,452 (±3,294) | 187,043 (±2,965) | 21.9 (±0.4) | 19.5 (±0.3) | 1.13 (±0.02) | 1.15 (193 tracts) |
| NRI trigger only (no claims) | 69 | 55,073 (±2,253) | 107,976 (±2,463) | 6.9 (±0.3) | 11.2 (±0.2) | 0.62 (±0.03) | 0.60 (54 tracts) |
| both triggers required (claims P75 AND NRI Very High) | 29 | 19,300 (±1,115) | 30,154 (±1,046) | 2.4 (±0.1) | 3.1 (±0.1) | 0.77 (±0.05) | 0.88 (16 tracts) |
| both triggers, NRI >= Relatively High | 126 | 83,058 (±2,348) | 122,481 (±2,386) | 10.4 (±0.3) | 12.7 (±0.2) | 0.82 (±0.03) | 0.82 (92 tracts) |
| SFHA by area overlap >= 50% | 283 | 210,225 (±3,832) | 264,865 (±3,709) | 26.4 (±0.4) | 27.5 (±0.3) | 0.96 (±0.02) | 0.94 (231 tracts) |
| SFHA by area overlap >= 1% (any) | 279 | 207,751 (±3,817) | 261,921 (±3,697) | 26.1 (±0.4) | 27.2 (±0.3) | 0.96 (±0.02) | 0.94 (220 tracts) |
| SFHA by area overlap >= 75% | 285 | 211,936 (±3,848) | 265,676 (±3,711) | 26.6 (±0.4) | 27.6 (±0.3) | 0.96 (±0.02) | 0.94 (232 tracts) |
| claims P90 only (no NRI) | 93 | 59,690 (±1,924) | 72,102 (±1,789) | 7.5 (±0.2) | 7.5 (±0.2) | 1.00 (±0.04) | 1.00 (61 tracts) |
| initial NRI threshold (>= Relatively High) + area overlap >= 1% | 573 | 421,541 (±5,580) | 602,897 (±5,876) | 53.0 (±0.5) | 62.7 (±0.4) | 0.84 (±0.01) | 0.81 (501 tracts) |

