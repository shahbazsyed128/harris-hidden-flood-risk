# Renter exposure in hidden-risk tracts

ACS: ACS 2020-2024 5-year, table B25003 (tenure), 2020 census tracts, Harris County, TX; retrieved 2026-12-15T06:14:13+00:00 via ACS table-based summary file (https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25003.dat).

**Headline (main definition):** 21.9% of Harris County renter households live in hidden-risk tracts, vs 19.5% of owner households (21.9% ±0.4 vs 19.5% ±0.3; ratio 1.13 ±0.02).

- Hidden-risk tracts: 243 of 1,115; renter households there: 174,452 (±3,294), owner households: 187,043 (±2,965).
- Renter share of households: 48.3% in hidden-risk tracts, 44.5% in all other tracts.
- County totals: 795,727 renter and 961,437 owner households (published county row (tract estimates sum to it exactly)).
- Ratio range across all 19 definition variants: 0.62 to 1.54.

## Join

1,115 of 1,115 TIGER 2020 tracts joined to an ACS row (ACS rows: 1,115). ACS tracts without a TIGER tract: none. TIGER tracts without ACS data: none.

## Reliability

- renter_share MOE: Census proportion formula; CV = (MOE / 1.645) / share. Low reliability: CV > 30% or a zero renter share (CV undefined).
- Low-reliability tracts: 200 of 1115 (35 of the 243 hidden-risk tracts, holding 7,196 renter households). Tracts with no occupied housing units (not rated): ['48201324102', '48201340201', '48201343601', '48201980100', '48201980400']. Median CV of renter_share: 15.7%.
- County-level shares sum many tracts, so their MOEs are small even when single tracts are unreliable.

## Interpretation

Tract-level (ecological) result: it says where renter and owner households live relative to hidden-risk tracts. It does not say that any individual renter or renter-occupied home is at risk. ACS tenure is not available by parcel, and all households of a hidden-risk tract are counted, including any inside the SFHA.

## Table 4

ACS 2020-2024 5-year, table B25003. Hidden-risk tract: a 2020 tract containing at least one hidden-risk residential parcel under the given definition. % of county renters (owners) = renter (owner) households in hidden-risk tracts / all renter (owner) households in the county. Ratio = % of renters / % of owners (> 1: renters over-represented). ± = 90% margin of error (ACS approximation formulas). Last column: the same ratio for tracts where >= 50% of residential parcels are hidden risk.

| Definition variant | Hidden-risk tracts | Renter households | Owner households | % of county renters | % of county owners | Ratio | Majority tracts: ratio |
|---|---|---|---|---|---|---|---|
| main definition | 243 | 174,452 (±3,294) | 187,043 (±2,965) | 21.9 (±0.4) | 19.5 (±0.3) | 1.13 (±0.02) | 1.15 (193 tracts) |
| claims: top tercile (P66.7) | 324 | 226,769 (±3,811) | 252,882 (±3,474) | 28.5 (±0.4) | 26.3 (±0.3) | 1.08 (±0.02) | 1.09 (269 tracts) |
| claims: top decile (P90) | 93 | 59,690 (±1,924) | 72,102 (±1,789) | 7.5 (±0.2) | 7.5 (±0.2) | 1.00 (±0.04) | 1.00 (61 tracts) |
| claims: since 2000 only | 242 | 170,553 (±3,254) | 186,498 (±2,959) | 21.4 (±0.4) | 19.4 (±0.3) | 1.10 (±0.02) | 1.12 (191 tracts) |
| claims: residential occupancy only | 241 | 165,556 (±3,259) | 191,670 (±3,006) | 20.8 (±0.4) | 19.9 (±0.3) | 1.04 (±0.02) | 1.05 (189 tracts) |
| min. parcels: none (option B) | 260 | 208,326 (±3,561) | 163,601 (±2,845) | 26.2 (±0.4) | 17.0 (±0.3) | 1.54 (±0.03) | 1.64 (211 tracts) |
| min. parcels: 25 | 245 | 180,758 (±3,331) | 184,894 (±2,989) | 22.7 (±0.4) | 19.2 (±0.3) | 1.18 (±0.03) | 1.21 (194 tracts) |
| min. parcels: 100 | 238 | 164,087 (±3,247) | 189,084 (±2,968) | 20.6 (±0.4) | 19.7 (±0.3) | 1.05 (±0.02) | 1.08 (190 tracts) |
| density per 1,000 res. accounts (option C) | 242 | 164,921 (±3,260) | 191,058 (±3,000) | 20.7 (±0.4) | 19.9 (±0.3) | 1.04 (±0.02) | 1.05 (191 tracts) |
| claims OR NRI Very High (definition before December 2026) | 283 | 210,225 (±3,832) | 264,865 (±3,709) | 26.4 (±0.4) | 27.5 (±0.3) | 0.96 (±0.02) | 0.94 (231 tracts) |
| claims OR NRI >= Relatively High (initial threshold) | 579 | 425,954 (±5,596) | 605,949 (±5,885) | 53.5 (±0.5) | 63.0 (±0.4) | 0.85 (±0.01) | 0.82 (517 tracts) |
| claims OR NRI >= Relatively Moderate | 884 | 633,776 (±6,720) | 860,253 (±6,960) | 79.6 (±0.5) | 89.5 (±0.3) | 0.89 (±0.01) | 0.87 (814 tracts) |
| claims OR inland NRI rating Very High (no coastal) | 283 | 210,225 (±3,832) | 264,865 (±3,709) | 26.4 (±0.4) | 27.5 (±0.3) | 0.96 (±0.02) | 0.94 (231 tracts) |
| NRI Very High only (no claims trigger) | 69 | 55,073 (±2,253) | 107,976 (±2,463) | 6.9 (±0.3) | 11.2 (±0.2) | 0.62 (±0.03) | 0.60 (54 tracts) |
| claims AND NRI Very High (both required) | 29 | 19,300 (±1,115) | 30,154 (±1,046) | 2.4 (±0.1) | 3.1 (±0.1) | 0.77 (±0.05) | 0.88 (16 tracts) |
| SFHA by area overlap >= 50% | 243 | 174,452 (±3,294) | 187,043 (±2,965) | 21.9 (±0.4) | 19.5 (±0.3) | 1.13 (±0.02) | 1.15 (193 tracts) |
| SFHA by area overlap >= 1% (any) | 239 | 171,978 (±3,276) | 184,099 (±2,950) | 21.6 (±0.4) | 19.1 (±0.3) | 1.13 (±0.03) | 1.16 (182 tracts) |
| SFHA by area overlap >= 75% | 245 | 176,163 (±3,312) | 187,854 (±2,967) | 22.1 (±0.4) | 19.5 (±0.3) | 1.13 (±0.02) | 1.15 (194 tracts) |
| claims OR NRI >= Relatively High + area overlap >= 1% | 573 | 421,541 (±5,580) | 602,897 (±5,876) | 53.0 (±0.5) | 62.7 (±0.4) | 0.84 (±0.01) | 0.81 (501 tracts) |

