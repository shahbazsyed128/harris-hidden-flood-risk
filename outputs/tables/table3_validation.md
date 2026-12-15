# Table 3. Hurricane Harvey validation

Hidden-risk flag built from claims before 2017 only (except the reference row). Source: `outputs/tables/validation.csv` (src/06_validation_harvey.py); design and weaknesses: `outputs/notes/validation.md`.

**Panel A.** Harvey NFIP claims per 1,000 residential parcels.

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| A: pre-2017 claims trigger (primary) | 260.40 | 55.80 | 15.00 | 3.72 | 2.95-4.69 |
| B: pre-2017 claims OR NRI Very High | 260.40 | 44.00 | 14.00 | 3.14 | 2.40-4.06 |
| A, zone = ratedFloodZone | 248.00 | 61.70 | 15.70 | 3.93 | 3.16-4.90 |
| A, residential-occupancy claims only | 242.80 | 53.70 | 14.00 | 3.83 | 2.96-4.89 |
| A, threshold P66.7 | 260.40 | 49.40 | 13.50 | 3.66 | 2.90-4.49 |
| A, threshold P90 | 260.40 | 57.10 | 19.20 | 2.97 | 2.11-4.11 |
| A, tracts with >= 95% of parcels on pre-Harvey FIRM panels | 240.90 | 47.50 | 15.70 | 3.02 | 2.38-3.79 |
| Reference (circular): all-years claims trigger, as on the map | 260.40 | 65.70 | 13.20 | 4.97 | 3.98-6.13 |

**Panel B.** Residential parcels inside the Copernicus EMSR229 radar flood extent (2017-08-28) per 1,000 parcels; no claims used. 100 m radar misses most urban flooding, and most parcels inside the extent were improved after 2017 (see the note).

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| Copernicus EMSR229 extent, parcel inside (no claims used) | 35.30 | 0.60 | 15.80 | 0.04 | 0.00-0.26 |
| Copernicus EMSR229 extent, parcel within 100 m (no claims used) | 44.20 | 2.70 | 25.90 | 0.10 | 0.01-0.51 |
| Copernicus EMSR229 extent, parcel inside, yr_impr <= 2017 (no claims used) | 2.80 | 0.60 | 1.70 | 0.36 | 0.00-1.63 |

