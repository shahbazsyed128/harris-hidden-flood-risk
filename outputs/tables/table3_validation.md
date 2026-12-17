# Table 3. Hurricane Harvey validation

Hidden-risk flag built from claims before 2017 only (except the reference row). Source: `outputs/tables/validation.csv` (src/06_validation_harvey.py); design and weaknesses: `outputs/notes/validation.md`.

**Panel A.** Harvey NFIP claims per 1,000 residential parcels.

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| A: pre-2017 claims trigger (primary) | 260.4 | 55.8 | 15.0 | 3.72 | 2.95-4.69 |
| B: pre-2017 claims OR NRI Very High | 260.4 | 44.0 | 14.0 | 3.14 | 2.40-4.06 |
| A, zone = ratedFloodZone | 248.0 | 61.7 | 15.7 | 3.93 | 3.16-4.90 |
| A, residential-occupancy claims only | 242.8 | 53.7 | 14.0 | 3.83 | 2.96-4.89 |
| A, threshold P66.7 | 260.4 | 49.4 | 13.5 | 3.66 | 2.90-4.49 |
| A, threshold P90 | 260.4 | 57.1 | 19.2 | 2.97 | 2.11-4.11 |
| A, tracts with >= 95% of parcels on pre-Harvey FIRM panels | 240.9 | 47.5 | 15.7 | 3.02 | 2.38-3.79 |
| A, parcels improved by 2017 (trigger and rates; year unknown dropped) | 289.6 | 58.0 | 17.6 | 3.30 | 2.63-4.13 |
| A, parcels improved by 2017 or year unknown (trigger and rates) | 289.5 | 58.0 | 17.6 | 3.30 | 2.63-4.13 |
| A, parcels improved by 2017 (rates only; trigger as primary) | 289.6 | 58.7 | 17.4 | 3.38 | 2.69-4.25 |
| A, trigger from claims before 2015 | 260.4 | 51.9 | 15.4 | 3.37 | 2.66-4.30 |
| A, trigger from claims before 2010 | 260.4 | 50.8 | 15.5 | 3.29 | 2.59-4.20 |
| Reference (circular): all-years claims trigger, as on the map | 260.4 | 65.7 | 13.2 | 4.97 | 3.98-6.13 |

**Panel B.** Residential parcels inside the Copernicus EMSR229 radar flood extent (2017-08-28) per 1,000 parcels; no claims used. 100 m radar misses most urban flooding, and most parcels inside the extent were improved after 2017 (see the note).

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| Copernicus EMSR229 extent, parcel inside (no claims used) | 35.3 | 0.6 | 15.8 | 0.04 | 0.00-0.26 |
| Copernicus EMSR229 extent, parcel within 100 m (no claims used) | 44.2 | 2.7 | 25.9 | 0.10 | 0.01-0.51 |
| Copernicus EMSR229 extent, parcel inside, HCAD year improved <= 2017 (no claims used) | 2.8 | 0.6 | 1.7 | 0.36 | 0.00-1.63 |

**Panel C.** USGS data, no claims used: residential parcels inside the USGS San Jacinto basin Harvey inundation polygon (interpolated from surveyed high-water marks on a terrain model; parcels inside its mapped boundary in north Harris only), and parcels within 250 m or 500 m of a USGS STN Harvey high-water mark (county-wide), per 1,000 parcels. High-water marks are not placed at random (see the note).

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| USGS San Jacinto inundation polygon, parcel inside (mapped boundary only; no claims used) | 730.6 | 201.9 | 99.0 | 2.04 | 1.02-3.82 |
| USGS San Jacinto inundation polygon, parcel inside, HCAD year improved <= 2017 (mapped boundary only; no claims used) | 661.1 | 203.7 | 97.1 | 2.10 | 1.01-3.98 |
| USGS STN Harvey high-water marks, parcel within 250 m (no claims used) | 28.9 | 32.7 | 8.4 | 3.90 | 1.98-6.53 |
| USGS STN Harvey high-water marks, parcel within 250 m, HCAD year improved <= 2017 (no claims used) | 29.2 | 32.9 | 9.2 | 3.58 | 1.74-6.10 |
| USGS STN Harvey high-water marks, parcel within 500 m (no claims used) | 96.8 | 102.3 | 36.6 | 2.79 | 1.80-4.18 |
| USGS STN Harvey high-water marks, parcel within 500 m, HCAD year improved <= 2017 (no claims used) | 99.4 | 103.7 | 39.4 | 2.64 | 1.69-3.82 |

