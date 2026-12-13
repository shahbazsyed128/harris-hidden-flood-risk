#!/usr/bin/env bash
# Phase 8b - build vector tiles (PMTiles) from the layers exported by src/08_export.py.
# Needs tippecanoe >= 2.17 (FlatGeobuf input, PMTiles output). Tested with tippecanoe 2.79.0.
# Runs on Linux/macOS/GitHub Actions (no Windows build of tippecanoe exists).
#
#   parcels layer: zoom 11-15. At low zooms the densest features are dropped so tiles stay under the
#                  size limit (--drop-densest-as-needed). Attributes c,h,t,z,g only.
#   tracts layer:  zoom 6-13, attributes g,d,n,r,tc,tn.
# Output: web/data/flood.pmtiles (override with OUT=...), plus web/data/tiles_build.json with size and settings.
set -euo pipefail

IN="${IN:-data/processed/web}"
OUT="${OUT:-web/data}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT"

tippecanoe --version

tippecanoe --force --quiet -o "$TMP/parcels.pmtiles" -l parcels \
  --minimum-zoom=11 --maximum-zoom=15 \
  --drop-densest-as-needed --extend-zooms-if-still-dropping \
  --detect-shared-borders --simplification=2 \
  -y c -y h -y t -y z -y g \
  "$IN/parcels.fgb"

tippecanoe --force --quiet -o "$TMP/tracts.pmtiles" -l tracts \
  --minimum-zoom=6 --maximum-zoom=13 \
  --detect-shared-borders --no-tile-size-limit \
  -y g -y d -y n -y r -y tc -y tn \
  "$IN/tracts.fgb"

tile-join --force --no-tile-size-limit -o "$OUT/flood.pmtiles" "$TMP/parcels.pmtiles" "$TMP/tracts.pmtiles"

BYTES=$(stat -c %s "$OUT/flood.pmtiles" 2>/dev/null || stat -f %z "$OUT/flood.pmtiles")
cat > "$OUT/tiles_build.json" <<EOF
{"file": "flood.pmtiles", "bytes": $BYTES, "tippecanoe": "$(tippecanoe --version 2>&1 | head -1)",
 "parcels_zoom": [11, 15], "tracts_zoom": [6, 13], "built_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"}
EOF
echo "flood.pmtiles: $(( BYTES / 1000000 )) MB"
