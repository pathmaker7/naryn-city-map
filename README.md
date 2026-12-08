# naryn-city-map

**Live map (updated every night):** https://pathmaker7.github.io/naryn-city-map/ · **Benchmark vs 2GIS and Yandex:** https://pathmaker7.github.io/naryn-city-map/benchmark.html

An offline, open map of Naryn City, Kyrgyzstan, built from OpenStreetMap data, plus
downloadable data files and an audit of what that data does and does not establish.

It is **not** a navigation, routing, taxi or traffic product. Road data is kept with
OSM node ids and routing tags so a routing engine could use it later; no routing is built.
Nothing here uses a paid service, an API key, or a hosted map service at runtime.

## Words used in this project

| Word | Meaning |
|---|---|
| mapped | the object exists in the OSM snapshot |
| checked | a defined automated check ran on it (listed in `report/audit.md`) |
| verified | an independent source or a local reviewer confirmed it, recorded in `reviews/completed.csv` |
| unknown | the available evidence does not establish it |

As of the first build, **nothing is verified**: no review has been recorded and no
independent reference data with a compatible licence was found (see Limitations).

## Quick start (after a build)

```sh
python3 scripts/serve.py          # then open http://127.0.0.1:8642/
```

The server binds to 127.0.0.1 only. Every file the page loads (MapLibre, glyphs, data)
is served from `web/`; the page makes no other request. You can disconnect from the
network after the build and the map still works (this is what `tests/test_offline_map.py` checks).

## Clean rebuild

Requirements: macOS or Linux, `curl`, [osmium-tool](https://osmcode.org/osmium-tool/)
(`brew install osmium-tool` or `apt install osmium-tool`), [uv](https://docs.astral.sh/uv/),
about 200 MB of disk.

```sh
scripts/all.sh
```

which runs, in order:

| Step | Command | Writes |
|---|---|---|
| 1. Source snapshot | `scripts/fetch.sh` | `data/source/kyrgyzstan.osm.pbf`, `provenance.json`; Microsoft footprint tile in `data/source/ms/` |
| 2. Web assets | `scripts/vendor.sh` | `web/vendor/` (MapLibre GL JS 6.21.0, Noto Sans glyphs, pinned) |
| 3. Python env | `uv sync` and `uv run playwright install chromium` | `.venv/`, browser for the test |
| 4. Extract + export | `uv run python scripts/build.py` | `data/build/`, `data/export/naryn.gpkg` + GeoJSON + `manifest.json`, `web/data/` |
| 5. Audit | `uv run python scripts/audit.py`, `benchmark.py`, `fieldwork.py` | `report/audit.md`, `audit.json`, `review.geojson`, `review_tasks.csv`, `field_plan.csv`, `field_roads.csv`; `web/data/benchmark.json` |
| 6. Tests | `uv run pytest -q` | `report/screenshot.png` |

Generated data (`data/`, `web/data/`, `web/vendor/`) is not committed; the commands
above regenerate it. The audit report and review layer are committed so they can be
read without building.

### What the build does

1. Downloads the Geofabrik Kyrgyzstan extract, checks its md5, records the resolved
   dated URL and the replication timestamp.
2. Pulls OSM relation **15577641** and **stops the build** unless it is still
   `boundary=administrative`, `name:en=Naryn City`, `wikidata=Q311946`, one valid polygon.
   The area is the city boundary only, not Naryn Region.
3. `osmium extract -s smart` with that polygon. Ways crossing the boundary are kept
   **whole** (no clipping), so roads leaving the city stay connected; each feature has
   `in_city` = intersects the city polygon. Multipolygons are kept complete.
4. Exports layers `boundary`, `roads`, `buildings`, `pois`, `addresses`, `landcover`, `waterways` to GeoPackage
   and GeoJSON. Each feature keeps `osm_id` (`n`/`w`/`r` + id), `osm_version`,
   `osm_timestamp`, and all OSM tags as JSON in `tags`.

## Automatic nightly update

`.github/workflows/update.yml` runs every night at 03:30 UTC (09:30 Bishkek) and on
demand (Actions tab, "Run workflow"): it downloads the newest OSM snapshot, rebuilds,
audits, runs every test, commits `report/` (with one new row in `report/history.csv`
per snapshot, so progress on house numbers, street names and places shows over time)
and publishes `web/` to GitHub Pages. Any OSM edit made in Naryn shows up the next day.
If a test fails, nothing is published and the old site stays up.

## Updating the data

Run `scripts/all.sh` again. Then compare `report/audit.md` with the committed version
(`git diff report/`) to review what changed: counts, new warnings, the baseline table.
The tests do not pin counts from an old snapshot; they check internal consistency,
the boundary identity, provenance, traceability and loose sanity floors.

## Reviewing (how something becomes "verified")

1. Open `report/review_tasks.csv`: a small fixed set of tasks (each topology warning,
   plus 15 street names sampled with a fixed seed).
2. Check each task on the ground or against a source whose licence allows it.
3. Record the result in `reviews/completed.csv` (copy `reviews/completed.example.csv`):
   `task_id, osm_ids, fact, result, reviewer, date, evidence`, where `fact` is one of
   `road_geometry, road_connectivity, street_name, building, address, routing_rule, place`
   and `result` is `confirmed`, `corrected` or `rejected`.
4. Rerun `uv run python scripts/audit.py`. Only `confirmed` rows count as verified.

Fixes belong in OpenStreetMap itself, made by a person under OSM's rules. This project
**never uploads anything to OSM**; do not import candidates or bulk edits without the
OSM import guidelines and explicit approval.

## The map

Two tabs in the side panel:

- **Map**: search (places in every name language, streets, addresses), category
  buttons (Food, Shops, Health, Education, Banks, Transport, Hotels, Government,
  Parks, Worship, Water and waste points), a place card with address, hours, phone
  and website when OSM has them, water, parks and land use drawn under the streets.
- **Improve the map**: six numbered steps, the field plan layer, warnings and ML
  candidates, and on any click "Fix this in OpenStreetMap", "Add a missing place
  here" and "Leave a note". These are links to openstreetmap.org opened only when
  clicked; the map itself loads nothing from the internet.
- `benchmark.html`: score 60 sample items against 2GIS and Yandex (see docs/SURVEY.md).

## Sources and licences

| Source | Used for | Licence | Retrieved |
|---|---|---|---|
| OpenStreetMap via Geofabrik `kyrgyzstan-latest.osm.pbf` | all map data | ODbL 1.0, (c) OpenStreetMap contributors | see `data/source/provenance.json` |
| Microsoft Global ML Building Footprints, release 2026-02-03, quadkey 121323322 | candidate layer only, never merged | CDLA Permissive 2.0 | see `data/source/ms/provenance.json` |
| MapLibre GL JS 6.21.0 (npm) | map renderer | BSD-3-Clause | build time |
| Noto Sans glyphs (openmaptiles/fonts, commit 025ff2b) | label font | SIL OFL 1.1 | build time |

Full inventory of sources that were checked and rejected (OpenAerialMap, Google Open
Buildings, Overture, data.gov.kg, Esri, Bing, Mapbox, Sentinel-2, Maxar, HDX), with the
queries and quotes: [docs/sources-research-2026-12-08.md](docs/sources-research-2026-12-08.md).
Licences: software [LICENSE](LICENSE) (MIT), data [DATA_LICENSE.md](DATA_LICENSE.md).

## Limitations

- **No accuracy claim.** The audit measures what OSM contains and runs automated checks.
  It does not show that roads, buildings, names or addresses match the real city.
- **No independent imagery.** OpenAerialMap returned 0 aerial images for the area
  (2026-12-08); Maxar, Planet and NOAA open collections returned 0. Bing and Mapbox
  permit tracing only inside OSM editors; Esri's permission needs a legal read and is a
  hosted service. Sentinel-2 (10 m) is too coarse for buildings. So positional accuracy
  and current existence of features are **not verified**.
- **No address or street-name reference.** No openly licensed Kyrgyz address registry or
  street register was found. Address counts are tag counts, not completeness; street
  names, `name:ky/ru/en` translations and transliterations are **not verified**.
- **Routing facts unknown.** Only a handful of segments carry oneway, access, maxspeed or
  lanes, and the extract has no turn-restriction relations. A missing tag can mean the
  OSM default or simply unrecorded; the data cannot tell which. Not navigation-ready.
- **Automated warnings are not errors.** Almost-junctions, overlaps, possible duplicate
  places and fixme tags all need a human look. Dead ends are counted, not flagged,
  because most are real.
- **ML candidates are not buildings.** Microsoft footprints that touch no OSM building
  may be OSM gaps, demolished buildings or ML errors; the source gives no confidence
  value or imagery date for them.
- **Hosting.** This is built to run locally and to be copied as files. Free public
  hosting is not promised.

## Costs

Zero. Every download used (Geofabrik, Microsoft footprints, npm registry, GitHub raw
files) is free and needs no account or key. No paid API, dataset, imagery or
subscription is used.

## Layout

```
scripts/   fetch.sh vendor.sh build.py audit.py serve.py all.sh
web/       index.html app.js   (+ generated data/ and vendor/)
tests/     test_pipeline.py test_offline_map.py
report/    audit.md audit.json review.geojson review_tasks.csv (generated, committed)
docs/      source research with evidence
reviews/   completed.example.csv (format for recorded reviews)
```
