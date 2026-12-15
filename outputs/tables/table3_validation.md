# Table 3. Hurricane Harvey validation

Harvey NFIP claims per 1,000 residential parcels. Hidden-risk flag built from claims before 2017 only (except the reference row). Source: `outputs/tables/validation.csv` (src/06_validation_harvey.py); design and weaknesses: `outputs/notes/validation.md`.

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| A: pre-2017 claims trigger (primary) | 260.40 | 55.80 | 15.00 | 3.72 | 2.95-4.69 |
| B: pre-2017 claims OR NRI Very High | 260.40 | 44.00 | 14.00 | 3.14 | 2.40-4.06 |
| A, zone = ratedFloodZone | 248.00 | 61.70 | 15.70 | 3.93 | 3.16-4.90 |
| A, residential-occupancy claims only | 242.80 | 53.70 | 14.00 | 3.83 | 2.96-4.89 |
| A, threshold P66.7 | 260.40 | 49.40 | 13.50 | 3.66 | 2.90-4.49 |
| A, threshold P90 | 260.40 | 57.10 | 19.20 | 2.97 | 2.12-4.11 |
| A, tracts with >= 95% of parcels on pre-Harvey FIRM panels | 240.90 | 47.50 | 15.70 | 3.02 | 2.38-3.79 |
| Reference (circular): all-years claims trigger, as on the map | 260.40 | 65.70 | 13.20 | 4.97 | 3.98-6.13 |

