# Table 3. Hurricane Harvey validation

Hidden-risk flag built from claims before 2017 only (except the reference row), on the housing stock as of 2017. Source: `outputs/tables/validation.csv` (src/06_validation_harvey.py); design and weaknesses: `outputs/notes/validation.md`.

**Panel A.** Harvey NFIP claims per 1,000 residential parcels improved by 2017 (HCAD year improved), except the today's-parcels rows.

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| A: pre-2017 claims trigger (primary) | 289.6 | 58.0 | 17.6 | 3.30 | 2.63-4.13 |
| B: pre-2017 claims OR NRI Very High | 289.6 | 50.2 | 16.1 | 3.11 | 2.49-3.91 |
| A, zone = ratedFloodZone | 275.8 | 64.2 | 18.3 | 3.50 | 2.79-4.32 |
| A, residential-occupancy claims only | 270.0 | 55.7 | 16.4 | 3.39 | 2.65-4.29 |
| A, threshold P66.7 | 289.6 | 51.9 | 15.8 | 3.28 | 2.64-4.01 |
| A, threshold P90 | 289.6 | 56.8 | 22.2 | 2.55 | 1.82-3.55 |
| A, tracts with >= 95% of parcels on pre-Harvey FIRM panels | 257.2 | 50.0 | 17.8 | 2.81 | 2.21-3.54 |
| A, today's parcels (trigger and rates include homes improved after 2017) | 260.4 | 55.8 | 15.0 | 3.72 | 2.91-4.72 |
| A, today's parcels in the rates only (trigger as primary) | 260.4 | 54.2 | 15.2 | 3.56 | 2.79-4.55 |
| A, parcels of unknown year kept | 289.5 | 58.0 | 17.6 | 3.30 | 2.58-4.12 |
| A, trigger from claims before 2015 | 289.6 | 54.1 | 17.9 | 3.01 | 2.35-3.80 |
| A, trigger from claims before 2010 | 289.6 | 54.0 | 17.9 | 3.02 | 2.38-3.83 |
| Reference (circular): all-years claims trigger, as on the map | 289.6 | 69.6 | 15.3 | 4.56 | 3.65-5.64 |

**Panel B.** Residential parcels inside the Copernicus EMSR229 radar flood extent (2017-08-28) per 1,000 parcels; no claims used. 100 m radar misses most urban flooding, and most parcels inside the extent were improved after 2017 (see the note).

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| Copernicus EMSR229 extent, parcel inside (no claims used) | 35.3 | 0.7 | 15.8 | 0.04 | 0.00-0.29 |
| Copernicus EMSR229 extent, parcel within 100 m (no claims used) | 44.2 | 2.4 | 26.0 | 0.09 | 0.01-0.46 |
| Copernicus EMSR229 extent, parcel inside, HCAD year improved <= 2017 (no claims used) | 2.8 | 0.7 | 1.7 | 0.39 | 0.01-1.53 |

**Panel C.** USGS data, no claims used: residential parcels inside the USGS San Jacinto basin Harvey inundation polygon (interpolated from surveyed high-water marks on a terrain model; parcels inside its mapped boundary in north Harris only), and parcels within 250 m or 500 m of a USGS STN Harvey high-water mark (county-wide), per 1,000 parcels. High-water marks are not placed at random (see the note).

| Variant | SFHA rate | Hidden-risk rate | Neither rate | Rate ratio (hidden / neither) | 95% CI |
|---|---|---|---|---|---|
| USGS San Jacinto inundation polygon, parcel inside (mapped boundary only; no claims used) | 730.6 | 190.4 | 99.3 | 1.92 | 0.92-3.49 |
| USGS San Jacinto inundation polygon, parcel inside, HCAD year improved <= 2017 (mapped boundary only; no claims used) | 661.1 | 195.9 | 97.3 | 2.01 | 1.00-3.75 |
| USGS STN Harvey high-water marks, parcel within 250 m (no claims used) | 28.9 | 30.9 | 8.6 | 3.58 | 1.85-6.07 |
| USGS STN Harvey high-water marks, parcel within 250 m, HCAD year improved <= 2017 (no claims used) | 29.2 | 31.5 | 9.5 | 3.33 | 1.73-5.94 |
| USGS STN Harvey high-water marks, parcel within 500 m (no claims used) | 96.8 | 102.5 | 36.4 | 2.82 | 1.84-4.11 |
| USGS STN Harvey high-water marks, parcel within 500 m, HCAD year improved <= 2017 (no claims used) | 99.4 | 104.4 | 39.3 | 2.66 | 1.75-3.83 |

