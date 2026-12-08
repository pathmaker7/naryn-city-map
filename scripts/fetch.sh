#!/bin/sh
# Download the free Geofabrik Kyrgyzstan extract and record its provenance.
# Usage: scripts/fetch.sh   (re-run to update the source snapshot)
set -eu
cd "$(dirname "$0")/.."
SRC=data/source
mkdir -p "$SRC"
URL=https://download.geofabrik.de/asia/kyrgyzstan-latest.osm.pbf

curl -fsSL --retry 3 -o "$SRC/kyrgyzstan.osm.pbf" "$URL"
curl -fsSL --retry 3 -o "$SRC/kyrgyzstan.osm.pbf.md5" "$URL.md5"
# Geofabrik's md5 file names the dated file; compare the hash only.
want=$(cut -d' ' -f1 "$SRC/kyrgyzstan.osm.pbf.md5")
got=$( (md5sum "$SRC/kyrgyzstan.osm.pbf" 2>/dev/null || md5 -r "$SRC/kyrgyzstan.osm.pbf") | cut -d' ' -f1)
[ "$want" = "$got" ] || { echo "md5 mismatch: $want != $got" >&2; exit 1; }

# The final URL after redirects names the dated snapshot (e.g. kyrgyzstan-261207.osm.pbf).
final=$(curl -fsIL -o /dev/null -w '%{url_effective}' "$URL")
python3 - "$SRC" "$URL" "$final" "$got" <<'EOF'
import json, sys, datetime, subprocess
src, url, final, md5 = sys.argv[1:]
info = json.loads(subprocess.check_output(["osmium", "fileinfo", "-j", f"{src}/kyrgyzstan.osm.pbf"]))
json.dump({
    "source_url": url,
    "resolved_url": final,
    "md5": md5,
    "retrieved_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    "osmosis_replication_timestamp": info["header"]["option"].get("osmosis_replication_timestamp"),
    "header": info["header"]["option"],
    "license": "ODbL 1.0, (c) OpenStreetMap contributors",
}, open(f"{src}/provenance.json", "w"), indent=2)
print(open(f"{src}/provenance.json").read())
EOF

# Microsoft Global ML Building Footprints, release 2026-02-03, quadkey 121323322 (covers Naryn).
# License: CDLA Permissive 2.0. Used ONLY as a separate candidate layer, never merged into OSM data.
MS_URL="https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=Kyrgyzstan/quadkey=121323322/part-00197-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz"
mkdir -p "$SRC/ms"
curl -fsSL --retry 3 -o "$SRC/ms/121323322.csv.gz" "$MS_URL"
printf '{"source_url": "%s", "retrieved_utc": "%s", "license": "CDLA-Permissive-2.0"}\n' \
  "$MS_URL" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$SRC/ms/provenance.json"
