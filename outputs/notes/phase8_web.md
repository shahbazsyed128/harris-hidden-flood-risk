# Phase 8 - web map: tiles and load measurements

Build `7db113a` (GitHub Actions run 49149592033), official FEMA NFHL. Live site:
https://shahbazsyed128.github.io/harris-hidden-flood-risk/ . Tiles: Cloudflare R2 (`tiles.shahbazkazmi.com`,
bucket location Eastern North America) with a backup copy on GitHub Pages.

## Vector tiles (`src/08_tiles.sh`, tippecanoe 2.79.0; statistics from `src/08_tile_stats.py`)

File: 58.4 MB, 5,150 tiles, zoom 6-15, gzip-compressed Mapbox Vector Tiles.
Parcels from zoom 12; at zooms 12-13 only parcels inside the SFHA or with hidden risk; all parcels from zoom 14.
Sizes are compressed, as sent over the network. Feature counts include parcels repeated in neighbouring tiles.
Build checks passed: parcel and tract codes are numeric; the parcel layer is present at every zoom 12-15.

| Zoom | Tiles | Total KB | Median KB | P95 KB | Max KB | Parcel features | Tract features |
|---|---|---|---|---|---|---|---|
| 6 | 2 | 56 | 28.2 | 42.1 | 42.1 | 0 | 1,462 |
| 7 | 3 | 60 | 10.8 | 46.9 | 46.9 | 0 | 1,333 |
| 8 | 3 | 66 | 10.1 | 54.1 | 54.1 | 0 | 1,249 |
| 9 | 6 | 78 | 1.0 | 63.8 | 63.8 | 0 | 1,214 |
| 10 | 11 | 103 | 5.7 | 25.0 | 33.8 | 0 | 1,313 |
| 11 | 31 | 145 | 3.8 | 11.7 | 17.4 | 0 | 1,535 |
| 12 | 94 | 4,972 | 32.2 | 157.9 | 255.5 | 387,023 | 1,892 |
| 13 | 311 | 5,791 | 9.2 | 67.6 | 138.1 | 388,706 | 2,737 |
| 14 | 1,039 | 20,949 | 17.0 | 51.3 | 92.3 | 1,317,979 | 0 |
| 15 | 3,650 | 24,781 | 5.4 | 18.1 | 34.2 | 1,361,255 | 0 |

Largest tile: 255.5 KB (zoom 12). Full statistics: `outputs/tables/phase8_tiles.json`.

## Load measurements (`src/08_measure.mjs`)

Headless Chromium 160 on a GitHub-hosted Linux runner (US), 1366x768, 5 cold-cache runs, 2026-12-13 19:15 UTC.
WebGL was drawn in software (SwiftShader, no GPU), so "map ready" times are conservative; transfer sizes and
request counts do not depend on this. Tiles came from Cloudflare R2 in all 5 runs (no fallback). Cloudflare edge
caching was not active (`cf-cache-status: DYNAMIC`).

| Measure | Median | Range |
|---|---|---|
| First load: map ready (ms after navigation) | 2,558 | 2,439-3,116 |
| First load: PMTiles requests | 7 | 7 |
| First load: PMTiles KB | 96 | 96 |
| First load: last PMTiles response (ms after navigation) | 2,535 | 2,431-3,101 |
| First load: basemap requests / KB | 16 / 850 | - |
| First load: site files KB (HTML, JS, CSS, tract data) | 371 | - |
| Zoom 15 (Meyerland): map ready (ms after the jump) | 1,520 | 1,418-1,716 |
| Zoom 15: parcels drawn | 2,278 | - |
| Zoom 15: PMTiles requests / KB | 6 / 62 | - |
| Zoom 15: last PMTiles response (ms after the jump) | 1,518 | 1,415-1,717 |
| Zoom 15: basemap KB | 281 | - |

Reading: a first visit transfers about 1.3 MB in total, of which 96 KB is parcel and tract data (0.16% of the
58 MB tile file). A street-level view needs 6 tile requests (62 KB). At zoom 15 the map is ready
when the last tile arrives, so tile latency (uncached R2 reads), not drawing, sets the time; enabling Cloudflare
edge caching should shorten it. No request failed.
