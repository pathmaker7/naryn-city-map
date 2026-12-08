# Data licences

The software in this repository is MIT licensed (see LICENSE). The **data** it
downloads, generates and displays is licensed separately, as follows.

## OpenStreetMap data (all map layers and exports)

Map data (c) OpenStreetMap contributors, available under the
[Open Database License 1.0 (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/).
See https://www.openstreetmap.org/copyright.

Applies to: `data/source/kyrgyzstan.osm.pbf`, everything in `data/build/`,
`data/export/naryn.gpkg` and its GeoJSON layers, `web/data/*.geojson` except
`candidates.geojson`, and `report/review.geojson` (a derived database: it holds OSM
ids and positions).

If you share these files or a map made from them:
- credit "(c) OpenStreetMap contributors" with a link to the copyright page;
- a derived database you share publicly must also be offered under the ODbL;
- see the OSMF guidance: https://osmfoundation.org/wiki/Licence/Attribution_Guidelines

## Microsoft Global ML Building Footprints (candidate layer only)

`data/source/ms/`, `data/export/ms_building_candidates.geojson` and
`web/data/candidates.geojson` derive from Microsoft Global ML Building Footprints,
licensed by Microsoft under the
[Community Data License Agreement, Permissive 2.0](https://cdla.dev/permissive-2-0/).
These are kept in separate files and are never merged into the OSM layers.
Do not import them into OpenStreetMap without following the OSM import guidelines.

## Bundled third-party software and fonts (downloaded by scripts/vendor.sh)

- MapLibre GL JS 6.21.0: BSD-3-Clause, `web/vendor/maplibre/LICENSE.txt`.
- Noto Sans glyphs from openmaptiles/fonts: SIL Open Font License 1.1, `web/vendor/glyphs/OFL.txt`.
