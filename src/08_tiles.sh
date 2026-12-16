#!/usr/bin/env bash
# Phase 8b - build vector tiles (PMTiles) from the layers exported by src/08_export.py.
# Needs tippecanoe >= 2.17 (FlatGeobuf input, PMTiles output). Tested with tippecanoe 2.79.0.
# Runs on Linux/macOS/GitHub Actions (no Windows build of tippecanoe exists).
#
#   parcels layer: zoom 12-15. Below zoom 14 only the coloured parcels are kept (inside the SFHA, c == 0,
#                  or hidden risk, h == 1); the grey "no signal" parcels (about 70%) appear from zoom 14.
#                  If a tile is still over tippecanoe's 500 KB limit the densest features are dropped
#                  (--drop-densest-as-needed); the number dropped per zoom is recorded in tiles_build.json.
#                  Attributes c,h,t,z,g only.
#   tracts layer:  zoom 6-13, attributes g,d,n,r,tc,tn.
# Output: web/data/flood.pmtiles (override with OUT=...), plus web/data/tiles_build.json with the size per
# zoom level, the largest tiles and the build settings (src/08_tile_stats.py).
set -euo pipefail

IN="${IN:-data/processed/web}"
OUT="${OUT:-web/data}"
PYTHON="${PYTHON:-python}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT"

tippecanoe --version

# PARCEL_GEOMETRY=none (see src/08_export.py): no parcels.fgb, so the archive holds the tracts layer only.
# PARCEL_GEOMETRY=points: parcels.fgb holds interior points; the same settings apply.
if [ -f "$IN/parcels.fgb" ]; then
tippecanoe --force --quiet -o "$TMP/parcels.pmtiles" -l parcels \
  --minimum-zoom=12 --maximum-zoom=15 \
  -j '{"parcels": ["any", [">=", "$zoom", 14], ["in", "c", 0, "0"], ["in", "h", 1, "1"]]}' \
  --drop-densest-as-needed --extend-zooms-if-still-dropping \
  --detect-shared-borders --simplification=2 \
  -y c -y h -y t -y z -y g -T c:int -T h:int -T t:int \
  "$IN/parcels.fgb"
fi

tippecanoe --force --quiet -o "$TMP/tracts.pmtiles" -l tracts \
  --minimum-zoom=6 --maximum-zoom=13 \
  --detect-shared-borders --no-tile-size-limit \
  -y g -y d -y n -y r -y tc -y tn -T d:float -T n:int -T tc:int -T tn:int \
  "$IN/tracts.fgb"

if [ -f "$TMP/parcels.pmtiles" ]; then
  tile-join --force --no-tile-size-limit -o "$OUT/flood.pmtiles" "$TMP/parcels.pmtiles" "$TMP/tracts.pmtiles"
else
  cp "$TMP/tracts.pmtiles" "$OUT/flood.pmtiles"
fi

"$PYTHON" src/08_tile_stats.py "$OUT/flood.pmtiles" --out "$OUT/tiles_build.json" \
  --tippecanoe "$(tippecanoe --version 2>&1 | head -1)" \
  --layer-strategies parcels="$TMP/parcels.pmtiles" tracts="$TMP/tracts.pmtiles" \
  --require-number parcels:c,h,t tracts:d,n,tc,tn
