# Web map: performance and accessibility notes

Measured 2026-12-15. Every number below comes from a script in this repository; the raw results are in
`outputs/tables/perf_*.json`, `outputs/tables/phase8_tiles.json` and `outputs/notes/a11y_check.md`.

## What was measured

| Name | Site | Build |
|---|---|---|
| **Live** | https://shahbazsyed128.github.io/harris-hidden-flood-risk/ (tiles from Cloudflare R2) | `7db113a`, 2026-12-13. This is the last deployed build, from before Tasks 2-8, so it has the older front end. |
| **Local** | `python src/serve.py --port 8765` on the development machine | Current working tree (front end from Tasks 2-10). Its `flood.pmtiles` gives the same tile statistics as the live build (below). |

To bring the live site up to date, run the *Build site* workflow (Actions → Build site → Run workflow; it does not
run on push). After that, the live rows below can be measured again with the same commands.

Browser: headless Chromium 160 (Playwright) with WebGL drawn in software (SwiftShader, no GPU), so "map ready"
times are pessimistic for drawing; bytes and request counts do not depend on this. Every run starts with an empty
cache. The development machine is outside the US; network times to the live site include that distance.

Profiles (`src/08_measure.mjs`):
- **desktop**: 1366x768, no throttling.
- **mobile**: 390x844 phone viewport (touch, device scale 3), network throttled through the Chrome DevTools
  Protocol to Lighthouse's "Slow 4G" values (150 ms round trip, 1.6 Mbit/s down, 750 kbit/s up), CPU slowed 4x.
  These are emulated conditions, not a real phone.

Commands (run from a folder where the npm package `playwright` is installed, see `src/08_check_layout.mjs`):
```
node src/08_measure.mjs <site-url> perf.json 3                # desktop
PROFILE=mobile node src/08_measure.mjs <site-url> perf.json 3 # throttled mobile
node src/08_check_a11y.mjs <site-url> a11y_check.md           # also needs the npm package axe-core
python src/08_tile_stats.py web/data/flood.pmtiles
```

## Tile file (PMTiles)

`python src/08_tile_stats.py web/data/flood.pmtiles`: **58.4 MB**, 5,150 tiles, zoom 6-15, gzip-compressed vector
tiles; same as the live build (`outputs/notes/phase8_web.md`). Largest tile 255.5 KB (zoom 12). Parcels appear from
zoom 12 (only SFHA and hidden-risk parcels at zooms 12-13, all parcels from zoom 14). A viewer downloads only the
tiles in view, through HTTP range requests, never the whole file.

| Zoom | Tiles | Total KB | Median KB | P95 KB | Max KB |
|---|---|---|---|---|---|
| 6-11 | 56 | 508 | 1.0-28.2 | 11.7-63.8 | 63.8 |
| 12 | 94 | 4,972 | 32.2 | 157.9 | 255.5 |
| 13 | 311 | 5,791 | 9.2 | 67.6 | 138.1 |
| 14 | 1,039 | 20,949 | 17.0 | 51.3 | 92.3 |
| 15 | 3,650 | 24,781 | 5.4 | 18.1 | 34.2 |

## Load measurements (median of 3 cold-cache runs; range in `perf_*.json`)

| Measure | Live, desktop | Live, mobile (Slow 4G, CPU 4x) | Local, desktop | Local, mobile (Slow 4G, CPU 4x) |
|---|---|---|---|---|
| First load: map ready (ms after navigation) | 1,937 | 7,628 | 1,315 | 15,748 |
| First load: tile (PMTiles) requests | 7 | 4 | 1 | 1 |
| First load: tile KB | 96 | 83 | 16 | 16 |
| First load: basemap requests / KB | 16 / 850 | 9 / 549 | 16 / 850 | 9 / 549 |
| First load: site files KB (as transferred) | 371 | 520 | 1,714 (not compressed) | 1,714 (not compressed) |
| Street level (zoom 15): map ready (ms after the jump) | 1,262 | 2,550 | 1,337 | 2,404 |
| Zoom 15: tile requests / KB | 6 / 62 | 2 / 22 | 6 / 61 | 2 / 22 |
| Zoom 15: last tile response (ms after the jump) | 238 | 465 | 109 | 462 |
| Zoom 15: parcels drawn | 2,269 | 714 | 2,296 | 718 |
| Failed requests | none | none | cancelled basemap tiles only | none |

How to read this:

- **Tile requests on first load fell from 7 (96 KB) to 1 (16 KB)** in the current build. Since Task 5 the tract
  layer is off by default, and at the opening zoom no other tile layer is visible, so MapLibre fetches only the
  PMTiles header and directory. Tiles load once the user zooms in or turns a layer on.
- **Street level is cheap**: a zoom 15 view needs 2-6 tile requests and 22-62 KB, whatever the file size.
- **The local mobile time (15.7 s) is not representative.** `serve.py` does not compress, so 1.7 MB of JavaScript and
  JSON crosses the throttled link uncompressed. GitHub Pages serves the same files with gzip. Gzip sizes of the files
  the current build loads at start (`gzip -6`): MapLibre GL JS 305.7 KB, its worker 150.8 KB, `tracts.json` 62.0 KB,
  MapLibre CSS 10.2 KB, `app.js` 9.7 KB, PMTiles library 8.0 KB, `renter_exposure.json` 5.7 KB, `index.html` 4.7 KB,
  `style.css` 2.9 KB, other JSON and config 2.9 KB: **562.6 KB in total** (1 KB = 1,000 bytes in this list; the
  measurement tables use 1 KB = 1,024 bytes), of which MapLibre is 81%.
- **The live mobile time (7.6 s) is the better guide** to the deployed experience on a slow phone connection. On the
  throttled link the time is set mostly by bytes: 1,152 KB (site files 520, basemap 549, tiles 83) at 1.6 Mbit/s
  is about 5.9 s before any drawing. The current build loads about the same site bytes and
  fewer tile bytes, so a similar or slightly shorter time is expected. This should be confirmed by measuring again
  after the next deploy.
- "Site files KB" leaves out the MapLibre worker script: it is loaded by a web worker, and the page-level request
  events used by the script do not see it (the local raw total, 1,714 KB, matches the page files without the worker).
- Live desktop times here are lower than in `phase8_web.md` (first load 2,558 ms there), which was measured from a
  GitHub runner in the US with 5 runs; machine, location and number of runs differ, so only the order of magnitude
  should be compared.

Possible improvements, not made:
- Cloudflare edge caching for the tiles: R2 responses came back `cf-cache-status: DYNAMIC` (not cached) in
  `phase8_web.md`. A cache rule would cut street-level tile latency.
- The basemap (OpenFreeMap Positron) is the largest single item on first load (549-850 KB). A lighter style or a
  smaller set of label layers would help most on slow links.

## Accessibility

### Automated rules: `src/08_check_a11y.mjs` (axe-core 4.14.1, WCAG 2.0/2.1/2.2 A and AA rule tags)

| State | Violations before fixes | Violations after fixes |
|---|---|---|
| Desktop 1366x768, default view (key findings panel open) | none | none |
| About dialog open | none | none |
| Parcel popup open (zoom 16) | none | none |
| All optional layers on (legends shown) | `link-in-text-block` (3 map-credit links) | none |
| Phone 390x844, default view | `target-size` (map-credit button) | none |

Fixes made (`web/style.css`):
1. **The map credits were hidden behind the legend on phones.** Below 641 px the collapsed full-width legend
   covered the bottom-right corner, where MapLibre places the credits (OpenFreeMap, OpenMapTiles, OpenStreetMap)
   and the scale bar. axe-core found this as a touch target "partially obscured (32 px by 11 px)". The credits are a
   licence requirement, so the bottom-right controls now sit above the legend on narrow screens.
2. Map-credit links are underlined, so they do not rely on colour alone (WCAG 1.4.1).
3. On touch screens the compact credits button is 32x32 px instead of 24x24 px (WCAG 2.5.8 asks for at least 24 px,
   or enough spacing).

Items axe-core could not decide, checked by hand:
- *Colour contrast of the scale bar and map credits* (drawn over the map, so axe cannot see the background). Computed
  from MapLibre's CSS: scale text #333 on 75% white is 12.3:1 over the basemap land colour (#f2f3f0) and 9.8:1 even
  over a mid grey (#8a8a8a); credit links (75% black on 50% white) are 10.2:1. Both pass 4.5:1.
- *Label vs visible text of the close buttons*: they show the symbol "×" and are named "Close" / "Close popup".
  A symbol is not text, so WCAG 2.5.3 (label in name) is met.

Text colours used by the site (computed): body text #191919 on white 17.6:1; secondary text #666 on white 5.7:1 and
on the page background #f9f9f9 5.5:1; focus ring #1757ac on white 7.0:1 (non-text, needs 3:1). All pass.

### Keyboard

From page load, Tab reaches every control in this order, and each shows a visible focus indicator: search box,
Search button, About the data, the map, zoom in, zoom out, find my location, map credits (and its three links),
Key findings, Legend, then the four layer switches (`outputs/notes/a11y_check.md`). On the map, the arrow keys pan,
Enter opens the popup for the parcel under the centre crosshair and moves focus into it, and Escape closes it and
returns focus to the map. In the About dialog, Escape closes it. Search results are reached with the keyboard and
open the popup at the found address (Task 6).

### Colour of the parcel classes (open issue)

WCAG 1.4.11 asks for 3:1 between graphics that carry meaning and their surroundings. Against the basemap land colour
(#f2f3f0):

| Class | Colour | Swatch contrast | As drawn (fill opacity 0.75 at zoom 12) |
|---|---|---|---|
| Inside FEMA 100-year floodplain | #257de0 | 3.71:1 | 2.61:1 |
| Elevated tract-level flood history or risk rating | #f47230 | **2.58:1** | 2.07:1 |
| Outside, no tract-level signal | #d6d6d6 | 1.30:1 | 1.22:1 |

The grey class is meant to recede, and it carries the "no signal" meaning, so low contrast is a deliberate choice
there. **The orange class is below 3:1.** Mitigations already in place: every class is named in the legend and in
the popup, so colour is never the only cue; parcels have a white outline from zoom 14; the fill opacity rises from 0.75 at zoom 12 to 0.85 at
zoom 15, where most reading happens. A darker orange would meet 3:1 as a swatch: computed options are #d9581a (3.52:1;
2.94:1 drawn at 0.85) and #c94a10 (4.22:1; 3.44:1 drawn at 0.85). The same colour is used in the paper figures and the
key findings panel, so changing it is a design decision across the project, and it has not been made here.

### Not tested

- Screen readers (NVDA, JAWS, VoiceOver, TalkBack) by a person. Roles, names and the live status region are set, and
  axe-core checks them, but nobody has listened to the page.
- Real phones and real mobile networks (the mobile profile is emulated).
- Windows high-contrast / forced-colours mode.
