# Naryn City OSM audit

- Data timestamp (Geofabrik replication): **2026-12-07T21:21:35Z**
- Source file: https://download.geofabrik.de/asia/kyrgyzstan/kyrgyzstan-261207.osm.pbf
- Area: OSM relation r15577641 (Нарын шаары, version 4, last edited 2025-02-25T17:17:55Z), bounds [75.874672, 41.411562, 76.075612, 41.438724]
- Method: Counts objects whose geometry intersects the city polygon (ways crossing the boundary are counted and kept whole). Points must lie inside.
- Everything below is OSM content plus automated checks. None of it is ground truth.

## What is mapped, checked, verified, unknown

| Fact | Mapped (in OSM) | Checked (automated) | Verified (independent) | Unknown |
|---|---|---|---|---|
| Road geometry exists | 812 highway ways | topology: components, dead ends, crossings, duplicates | 0 | positional accuracy (no permitted current imagery reviewed) |
| Road connectivity | 684 drivable ways | 1 components, 2 almost-junctions, 0 crossings without node | 0 | whether flagged warnings are real errors |
| Street names | 266 of 549 motor-road segments named | presence and language tags only | 0 | correctness of every name; names of unnamed segments |
| Building footprints | 15859 building objects | validity, duplicates, overlaps, ML footprint cross-check | 0 | current existence and shape (no permitted current imagery reviewed) |
| Addresses | 296 objects with addr:housenumber | presence only | 0 | address of every other building; correctness of tagged ones (no official address registry found) |
| Routing rules (oneway, access, maxspeed, lanes, turn restrictions) | oneway 8, access 1, surface 35, maxspeed 30, lanes 10 (motor-road segments) | presence only | 0 | all untagged segments: default or unknown cannot be told apart |
| Places (amenity, shop, ...) | {"amenity": 734, "public_transport": 37, "tourism": 34, "shop": 260, "craft": 4, "office": 31, "historic": 11, "leisure": 49, "healthcare": 17} | duplicate proximity check | 0 | whether each place exists, is open, or is named correctly |

Completed independent reviews on file: 0. Verified counts come only from reviews/completed.csv.

## Road segments by class

OSM ways are segments. A street is often several ways, so these are not street counts.

| Group | Segments | Named | Unnamed |
|---|---|---|---|
| motor | 549 | 266 | 283 |
| pedestrian | 86 | 0 | 86 |
| service | 135 | 0 | 135 |
| track | 39 | 0 | 39 |
| other | 3 | 0 | 3 |

| highway= | Segments | Named | Unnamed |
|---|---|---|---|
| residential | 477 | 221 | 256 |
| service | 135 | 0 | 135 |
| footway | 85 | 0 | 85 |
| track | 39 | 0 | 39 |
| tertiary | 24 | 15 | 9 |
| primary | 18 | 13 | 5 |
| unclassified | 11 | 4 | 7 |
| trunk | 10 | 10 | 0 |
| secondary | 5 | 3 | 2 |
| construction | 3 | 0 | 3 |
| tertiary_link | 2 | 0 | 2 |
| living_street | 2 | 0 | 2 |
| path | 1 | 0 | 1 |

## Routing-relevant tags (presence only)

A missing tag can mean the OSM default applies (e.g. two-way) or that nobody recorded it. The data cannot tell these apart.

| Group | oneway | access | surface | maxspeed | lanes |
|---|---|---|---|---|---|
| motor | 8 | 1 | 35 | 30 | 10 |
| all | 10 | 1 | 36 | 30 | 10 |
| pedestrian | 0 | 0 | 1 | 0 | 0 |
| service | 2 | 0 | 0 | 0 | 0 |

Turn restriction relations in extract: 0

## Road topology

Graph: drivable = motor classes + service, edges between consecutive OSM node ids; tracks and pedestrian ways excluded.

- Drivable ways in extract: 684 (684 intersect the city)
- Connected components: 1; largest holds 684 ways; 0 ways sit outside it
- Dead-end nodes: {'total': 350, 'near_or_outside_boundary': 40, 'almost_junction': 2, 'plain': 308}
- Crossings without shared node (same level): 0
- Duplicate highway way groups: 0
- Self-intersecting roads: 0
- A dead end is often correct (cul-de-sac, yard). Ends near the boundary are where the city clip meets roads leaving town; they are counted, not flagged.

## Buildings, addresses, places

- Buildings: {'building_objects': 15859, 'building_polygons': 15857, 'invalid_geometry': 0, 'identical_duplicates': 0, 'overlap_pairs_over_50pct': 1, 'with_addr_housenumber': 271}
- Addresses: {'objects_with_addr_housenumber': 296, 'also_with_addr_street': 290, 'note': 'Separate measures. Their ratio to building count is NOT address completeness.'}
- Place categories: {'counts_by_key': {'amenity': 734, 'public_transport': 37, 'tourism': 34, 'shop': 260, 'craft': 4, 'office': 31, 'historic': 11, 'leisure': 49, 'healthcare': 17}, 'note': 'An object can carry several keys (e.g. amenity and shop), so these overlap.'}
- Language tags on named objects: {'name': 821, 'name:ky': 98, 'name:ru': 161, 'name:en': 149}
- Road language tags: {'name': 266, 'name:ky': 30, 'name:ru': 52, 'name:en': 47}
- Translated and transliterated names are unverified unless a review confirms them.
- Objects with fixme: 2

## Machine learning building candidates

- Source: Microsoft Global ML Building Footprints, https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=Kyrgyzstan/quadkey=121323322/part-00197-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz (CDLA Permissive 2.0, retrieved 2026-12-08T11:24:59Z)
- ML footprints intersecting city: 11339
- ML footprints touching no OSM building (candidates): 2102
- OSM buildings in city touching no ML footprint: 5227
- ML output is a cross-check, not ground truth. A mismatch can be an OSM gap, a demolished building, or an ML error.

## Automated warnings (report/review.geojson)

All are unreviewed automated warnings, not confirmed errors.

| Check | Count |
|---|---|
| almost_junction | 2 |
| fixme_tag | 2 |
| overlapping_buildings | 1 |
| possible_duplicate_poi | 1 |

Review tasks generated: 17 (report/review_tasks.csv)

## Comparison with the 2026-12-07 preliminary counts

Different tool (Overpass area query) and snapshot; differences are reported, not reconciled.

| Measure | 2026-12-07 Overpass | This build | Diff |
|---|---|---|---|
| highway_ways | 812 | 812 | +0 |
| named_highway_ways | 266 | 266 | +0 |
| building_objects | 15859 | 15859 | +0 |
| addr_housenumber | 296 | 296 | +0 |
| addr_housenumber_and_street | 290 | 290 | +0 |
| amenity | 734 | 734 | +0 |
| shop | 260 | 260 | +0 |
| tourism | 34 | 34 | +0 |
| public_transport | 37 | 37 | +0 |
| oneway | 10 | 10 | +0 |
| access | 1 | 1 | +0 |
| surface | 36 | 36 | +0 |
| maxspeed | 30 | 30 | +0 |
| lanes | 10 | 10 | +0 |
