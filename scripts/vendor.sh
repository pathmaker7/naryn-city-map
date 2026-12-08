#!/bin/sh
# Download pinned frontend assets into web/vendor so the map runs with no network.
# MapLibre GL JS (BSD-3-Clause) from the npm registry; Noto Sans glyphs (SIL OFL 1.1)
# from the openmaptiles/fonts gh-pages branch, pinned to a commit.
set -eu
cd "$(dirname "$0")/.."
MAPLIBRE=6.21.0
FONTS_COMMIT=025ff2b2f84cc0fdf11f7b1d74b3a784595fe7a4
FONT="Klokantech Noto Sans Regular"
V=web/vendor
mkdir -p "$V/maplibre" "$V/glyphs/$FONT"

tmp=$(mktemp -d)
curl -fsSL -o "$tmp/m.tgz" "https://registry.npmjs.org/maplibre-gl/-/maplibre-gl-$MAPLIBRE.tgz"
tar -xzf "$tmp/m.tgz" -C "$tmp"
cp "$tmp/package/dist/maplibre-gl.mjs" "$tmp/package/dist/maplibre-gl-worker.mjs" \
   "$tmp/package/dist/maplibre-gl.css" "$tmp/package/LICENSE.txt" "$V/maplibre/"
rm -rf "$tmp"

enc=$(printf %s "$FONT" | sed 's/ /%20/g')
# Latin, Cyrillic (Kyrgyz letters such as U+04A3, U+04E9, U+04AF), punctuation, № (U+2116).
# tests/test_pipeline.py fails if a label character needs a range not listed here.
for r in 0-255 256-511 1024-1279 8192-8447 8448-8703; do
  curl -fsSL -o "$V/glyphs/$FONT/$r.pbf" \
    "https://raw.githubusercontent.com/openmaptiles/fonts/$FONTS_COMMIT/$enc/$r.pbf"
done
curl -fsSL -o "$V/glyphs/OFL.txt" \
  "https://raw.githubusercontent.com/openmaptiles/fonts/master/noto-sans/LICENSE"
echo "vendored maplibre-gl $MAPLIBRE and $FONT glyphs into $V"
