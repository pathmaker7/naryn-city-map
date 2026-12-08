"""Audit the Naryn City extract: counts, road topology, review layer, candidates.

Run: uv run python scripts/audit.py   (after scripts/build.py)
Writes report/audit.json, report/audit.md, report/review.geojson,
report/review_tasks.csv, and copies the review/candidate layers to web/data.

Every finding here is an AUTOMATED WARNING. Nothing becomes "verified" unless a
person records it in reviews/completed.csv (see README).
"""
import csv
import gzip
import json
import math
import re
import random
from collections import Counter, defaultdict
from pathlib import Path

import shapely
from shapely.geometry import LineString, Point, mapping, shape
from shapely.strtree import STRtree

import build

ROOT = build.ROOT
BUILD = build.BUILD
REPORT = ROOT / "report"
WEB = build.WEB

MOTOR = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link",
         "trunk_link", "primary_link", "secondary_link", "tertiary_link",
         "unclassified", "residential", "living_street", "road"}
SERVICE = {"service"}
TRACK = {"track"}
PEDESTRIAN = {"footway", "path", "pedestrian", "steps", "cycleway", "bridleway",
              "corridor", "sidewalk", "crossing"}
ROUTING_TAGS = ["oneway", "access", "surface", "maxspeed", "lanes"]
LANG_TAGS = ["name", "name:ky", "name:ru", "name:en"]
POI_KEYS = build.POI_KEYS

# Thresholds (metres). Tunable; they decide what is flagged, not what is wrong.
ALMOST_JUNCTION_M = 5.0
BOUNDARY_NEAR_M = 30.0
POI_DUP_M = 15.0
BUILDING_OVERLAP = 0.5  # shared area / smaller building area

# ponytail: equirectangular metres around Naryn (41.43 N). Error < 0.1% across a
# 20 km city; switch to pyproj UTM 43N if the area grows to a region.
LAT0 = 41.43
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110574


def to_m(g):
    return shapely.transform(g, lambda c: c * [KX, KY])


def road_class(h):
    for name, group in (("motor", MOTOR), ("service", SERVICE), ("track", TRACK),
                        ("pedestrian", PEDESTRIAN)):
        if h in group:
            return name
    return "other"


def opl_unescape(s):
    return re.sub(r"%([0-9a-fA-F]+)%", lambda m: chr(int(m.group(1), 16)), s)


def read_opl(path):
    """Return {node_id: (lon, lat)} and [(way_id, tags, [node_ids])] from osmium OPL."""
    nodes, ways = {}, []
    for line in path.read_text().splitlines():
        parts = line.split(" ")
        kind, oid = parts[0][0], int(parts[0][1:])
        fields = {p[0]: p[1:] for p in parts[1:] if p}
        if kind == "n":
            nodes[oid] = (float(fields["x"]), float(fields["y"]))
        elif kind == "w":
            tags = dict(opl_unescape(kv).split("=", 1) for kv in fields.get("T", "").split(",") if kv)
            refs = [int(n[1:]) for n in fields.get("N", "").split(",") if n]
            ways.append((oid, tags, refs))
    return nodes, ways


def issue(issues, check, geom, osm_ids, message):
    issues.append({"type": "Feature", "geometry": mapping(geom), "properties": {
        "id": f"{check}-{len(issues) + 1}", "check": check, "osm_ids": ",".join(osm_ids),
        "message": message, "status": "automated warning, not reviewed"}})


def topology(nodes, ways, city, issues):
    """Road graph checks on real OSM node ids (not on coordinates)."""
    city_m = to_m(city)
    boundary_m = city_m.boundary
    lines = {}
    for wid, tags, refs in ways:
        if len(refs) >= 2 and all(r in nodes for r in refs):
            lines[wid] = LineString([nodes[r] for r in refs])
    drive = [(w, t, r) for w, t, r in ways
             if road_class(t.get("highway")) in ("motor", "service") and w in lines]
    in_city = {w for w, _, _ in drive if lines[w].intersects(city)}

    # Connected components via union-find over shared node ids.
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    degree = Counter()
    for _, _, refs in drive:
        for a, b in zip(refs, refs[1:]):
            parent[find(a)] = find(b)
            degree[a] += 1
            degree[b] += 1
    comps = defaultdict(list)
    for w, _, refs in drive:
        comps[find(refs[0])].append(w)
    sizes = sorted(comps.values(), key=len, reverse=True)
    main = set(sizes[0]) if sizes else set()
    for comp in sizes[1:]:
        g = shapely.union_all([lines[w] for w in comp])
        issue(issues, "disconnected_road_component", g.representative_point(),
              [f"w{w}" for w in comp],
              f"{len(comp)} drivable way(s) not connected to the main road network")

    # Dead ends: degree-1 nodes at way ends.
    way_tree_ids = [w for w, _, _ in drive]
    tree = STRtree([to_m(lines[w]) for w in way_tree_ids])
    node_ways = defaultdict(set)
    for w, _, refs in drive:
        for r in refs:
            node_ways[r].add(w)
    dead = {"total": 0, "near_or_outside_boundary": 0, "almost_junction": 0, "plain": 0}
    for w, _, refs in drive:
        for end in (refs[0], refs[-1]):
            if degree[end] != 1:
                continue
            dead["total"] += 1
            p = to_m(Point(nodes[end]))
            if not city_m.contains(p) or p.distance(boundary_m) <= BOUNDARY_NEAR_M:
                dead["near_or_outside_boundary"] += 1
                continue
            near = [way_tree_ids[i] for i in tree.query(p.buffer(ALMOST_JUNCTION_M))
                    if way_tree_ids[i] not in node_ways[end]
                    and tree.geometries[i].distance(p) <= ALMOST_JUNCTION_M]
            if near:
                dead["almost_junction"] += 1
                issue(issues, "almost_junction", Point(nodes[end]),
                      [f"w{w}", f"n{end}", *[f"w{x}" for x in near]],
                      f"road end node is within {ALMOST_JUNCTION_M:g} m of another drivable way "
                      "but not connected; may be a missing junction or correct (e.g. barrier, level)")
            else:
                dead["plain"] += 1

    # Crossings without a shared node (same level only).
    def level(t):
        return (t.get("bridge", "no") not in ("no",), t.get("tunnel", "no") not in ("no",), t.get("layer", "0"))
    tags_of = {w: t for w, t, _ in drive}
    refs_of = {w: set(r) for w, _, r in drive}
    geoms = [lines[w] for w in way_tree_ids]
    deg_tree = STRtree(geoms)
    crossings, seen = 0, set()
    for i, j in zip(*deg_tree.query(geoms, predicate="crosses")):
        a, b = way_tree_ids[i], way_tree_ids[j]
        if a >= b or (a, b) in seen or level(tags_of[a]) != level(tags_of[b]):
            continue
        seen.add((a, b))
        shared = [Point(nodes[n]) for n in refs_of[a] & refs_of[b]]
        pts = shapely.get_parts(lines[a].intersection(lines[b]))
        for pt in pts:
            if pt.geom_type == "Point" and not any(to_m(pt).distance(to_m(s)) < 0.5 for s in shared):
                crossings += 1
                issue(issues, "crossing_without_junction", pt, [f"w{a}", f"w{b}"],
                      "two drivable ways on the same level cross without a shared node")

    # Duplicate ways: same node sequence, either direction.
    by_seq = defaultdict(list)
    for w, t, refs in ways:
        if "highway" in t:
            by_seq[min(tuple(refs), tuple(reversed(refs)))].append(w)
    dup_ways = [ws for ws in by_seq.values() if len(ws) > 1]
    for ws in dup_ways:
        issue(issues, "duplicate_highway_way", lines[ws[0]].representative_point(),
              [f"w{w}" for w in ws], "highway ways with identical node lists")

    selfx = [w for w, _, _ in drive if not lines[w].is_simple]
    for w in selfx:
        issue(issues, "self_intersecting_road", lines[w].representative_point(), [f"w{w}"],
              "road line crosses itself")

    return {
        "graph": "drivable = motor classes + service, edges between consecutive OSM node ids; "
                 "tracks and pedestrian ways excluded",
        "drivable_ways_in_extract": len(drive),
        "drivable_ways_intersecting_city": len(in_city),
        "components": len(sizes),
        "largest_component_ways": len(main),
        "ways_outside_largest_component": sum(len(c) for c in sizes[1:]),
        "dead_end_nodes": dead,
        "crossings_without_junction": crossings,
        "duplicate_highway_way_groups": len(dup_ways),
        "self_intersecting_roads": len(selfx),
        "thresholds_m": {"almost_junction": ALMOST_JUNCTION_M, "boundary_near": BOUNDARY_NEAR_M},
    }


def highway_counts(nodes, ways, city):
    """Segment counts by class. OSM ways are segments, not unique streets."""
    by_class = defaultdict(Counter)
    tag_presence = defaultdict(Counter)
    lang = Counter()
    n_in = 0
    for wid, t, refs in ways:
        if len(refs) < 2 or not any(r in nodes for r in refs):
            continue
        geom = LineString([nodes[r] for r in refs if r in nodes]) if sum(r in nodes for r in refs) > 1 else None
        if geom is None or not geom.intersects(city):
            continue
        n_in += 1
        h = t["highway"]
        c = by_class[h]
        c["segments"] += 1
        c["named" if "name" in t else "unnamed"] += 1
        for k in ROUTING_TAGS:
            if k in t:
                tag_presence[road_class(h)][k] += 1
                tag_presence["all"][k] += 1
        for k in LANG_TAGS:
            if k in t:
                lang[k] += 1
    groups = defaultdict(Counter)
    for h, c in by_class.items():
        groups[road_class(h)].update(c)
    return {
        "highway_ways_intersecting_city": n_in,
        "by_highway_value": {h: dict(c) for h, c in sorted(by_class.items(), key=lambda x: -x[1]["segments"])},
        "by_group": {g: dict(c) for g, c in groups.items()},
        "routing_tag_presence": {g: dict(c) for g, c in tag_presence.items()},
        "road_language_tags": dict(lang),
    }


def feature_checks(rows, issues):
    buildings = [r for r in rows if r["in_city"] and "building" in r["tags"]]
    polys = [r for r in buildings if r["geometry"].geom_type.endswith("Polygon")]
    invalid = 0
    for r in polys:
        if not r["geometry"].is_valid:
            invalid += 1
            issue(issues, "invalid_building_geometry", r["geometry"].representative_point(),
                  [r["osm_id"]], shapely.validation.explain_validity(r["geometry"]))
    pm = [to_m(r["geometry"].buffer(0) if not r["geometry"].is_valid else r["geometry"]) for r in polys]
    tree = STRtree(pm)
    overlaps = dups = 0
    for i, j in zip(*tree.query(pm, predicate="intersects")):
        if i >= j:
            continue
        a, b = pm[i], pm[j]
        inter = a.intersection(b).area
        small = min(a.area, b.area) or 1
        if a.equals(b):
            dups += 1
            check, msg = "duplicate_building", "identical building geometry"
        elif inter / small > BUILDING_OVERLAP:
            overlaps += 1
            check, msg = "overlapping_buildings", f"buildings share {inter / small:.0%} of the smaller footprint"
        else:
            continue
        issue(issues, check, polys[i]["geometry"].representative_point(),
              [polys[i]["osm_id"], polys[j]["osm_id"]], msg)

    # POIs: same key, value and name within POI_DUP_M metres.
    pois = []
    for r in rows:
        if not r["in_city"]:
            continue
        key = next((k for k in POI_KEYS if k in r["tags"]), None)
        if key:
            pois.append((r, key, r["tags"][key], r["tags"].get("name")))
    pts = [to_m(r["geometry"].representative_point()) for r, *_ in pois]
    ptree = STRtree(pts)
    poi_dups = 0
    for i, j in zip(*ptree.query(pts, predicate="dwithin", distance=POI_DUP_M)):
        if i < j and pois[i][1:] == pois[j][1:] and pois[i][3]:
            poi_dups += 1
            issue(issues, "possible_duplicate_poi", pois[i][0]["geometry"].representative_point(),
                  [pois[i][0]["osm_id"], pois[j][0]["osm_id"]],
                  f"same {pois[i][1]}={pois[i][2]} and name within {POI_DUP_M:g} m")

    fixme = 0
    for r in rows:
        keys = [k for k in r["tags"] if k.lower().startswith("fixme")]
        if r["in_city"] and keys:
            fixme += 1
            issue(issues, "fixme_tag", r["geometry"].representative_point(), [r["osm_id"]],
                  "; ".join(f"{k}={r['tags'][k]}" for k in keys))

    addr = [r for r in rows if r["in_city"] and "addr:housenumber" in r["tags"]]
    cat = Counter()
    for r in rows:
        if r["in_city"]:
            for k in POI_KEYS:
                if k in r["tags"]:
                    cat[k] += 1
    named = [r for r in rows if r["in_city"] and "name" in r["tags"]]
    return {
        "buildings": {
            "building_objects": len(buildings),
            "building_polygons": len(polys),
            "invalid_geometry": invalid,
            "identical_duplicates": dups,
            "overlap_pairs_over_50pct": overlaps,
            "with_addr_housenumber": sum("addr:housenumber" in r["tags"] for r in buildings),
        },
        "addresses": {
            "objects_with_addr_housenumber": len(addr),
            "also_with_addr_street": sum("addr:street" in r["tags"] for r in addr),
            "note": "Separate measures. Their ratio to building count is NOT address completeness.",
        },
        "place_categories": {
            "counts_by_key": dict(cat),
            "note": "An object can carry several keys (e.g. amenity and shop), so these overlap.",
        },
        "language_tags_all_named_objects": {k: sum(k in r["tags"] for r in named) for k in LANG_TAGS},
        "possible_duplicate_pois": poi_dups,
        "objects_with_fixme": fixme,
    }


def ms_candidates(rows, city):
    """Microsoft ML footprints in the city that touch no OSM building: review candidates only."""
    src = ROOT / "data/source/ms/121323322.csv.gz"
    if not src.exists():
        return None, []
    prov = json.loads((src.parent / "provenance.json").read_text())
    ms = []
    with gzip.open(src, "rt") as fh:
        for line in fh:
            g = shape(json.loads(line)["geometry"])
            if g.intersects(city):
                ms.append(g)
    osm = [r["geometry"] for r in rows if "building" in r["tags"]
           and r["geometry"].geom_type.endswith("Polygon")]
    tree = STRtree(osm)
    unmatched = [g for g in ms if len(tree.query(g, predicate="intersects")) == 0]
    ms_tree = STRtree(ms)
    osm_in = [g for g in osm if g.intersects(city)]
    osm_without_ms = sum(len(ms_tree.query(g, predicate="intersects")) == 0 for g in osm_in)
    feats = [{"type": "Feature", "geometry": mapping(g), "properties": {
        "id": f"ms-{i + 1}", "source": "Microsoft Global ML Building Footprints",
        "release": "2026-02-03", "license": "CDLA-Permissive-2.0",
        "method": "ML-detected footprint not intersecting any OSM building",
        "confidence": "not provided by source (-1)", "imagery_date": "not provided by source",
        "status": "candidate, not reviewed"}} for i, g in enumerate(unmatched)]
    stats = {"source": prov, "ms_footprints_intersecting_city": len(ms),
             "ms_without_any_osm_building": len(unmatched),
             "osm_buildings_in_city_without_any_ms_footprint": osm_without_ms,
             "note": "ML output is a cross-check, not ground truth. A mismatch can be an OSM gap, "
                     "a demolished building, or an ML error."}
    return stats, feats


def completed_reviews():
    path = ROOT / "reviews/completed.csv"
    if not path.exists():
        return []
    return [r for r in csv.DictReader(path.open()) if r.get("result") and r.get("reviewer")]


def review_tasks(issues, ways, nodes, city):
    """A small, fixed-seed task list for a local reviewer."""
    rng = random.Random(20261208)
    tasks = [(i["properties"]["id"], i["properties"]["check"], i["properties"]["osm_ids"],
              "Confirm on the ground or with permitted imagery whether this warning is a real error",
              i["geometry"]["coordinates"]) for i in issues
             if i["properties"]["check"] in ("almost_junction", "crossing_without_junction",
                                              "disconnected_road_component")]
    named = [(w, t, refs) for w, t, refs in ways if "name" in t and road_class(t["highway"]) == "motor"
             and LineString([nodes[r] for r in refs]).intersects(city)]
    for w, t, refs in rng.sample(named, min(15, len(named))):
        p = LineString([nodes[r] for r in refs]).interpolate(0.5, normalized=True)
        tasks.append((f"name-w{w}", "street_name", f"w{w}",
                      f"Confirm street name on a local sign or official source: {t['name']}",
                      [p.x, p.y]))
    with (REPORT / "review_tasks.csv").open("w", newline="") as fh:
        out = csv.writer(fh)
        out.writerow(["task_id", "check", "osm_ids", "question", "lon", "lat"])
        for tid, check, ids, q, (x, y) in tasks:
            out.writerow([tid, check, ids, q, round(x, 6), round(y, 6)])
    return len(tasks)


def status_table(hw, feats, topo, cand, reviews):
    verified = Counter(r["fact"] for r in reviews if r["result"] == "confirmed")
    motor = hw["by_group"].get("motor", {})
    tp = hw["routing_tag_presence"].get("motor", {})
    return [
        {"fact": "Road geometry exists", "mapped": f"{hw['highway_ways_intersecting_city']} highway ways",
         "checked": "topology: components, dead ends, crossings, duplicates",
         "verified": verified["road_geometry"], "unknown": "positional accuracy (no permitted current imagery reviewed)"},
        {"fact": "Road connectivity", "mapped": f"{topo['drivable_ways_in_extract']} drivable ways",
         "checked": f"{topo['components']} components, {topo['dead_end_nodes']['almost_junction']} almost-junctions, "
                    f"{topo['crossings_without_junction']} crossings without node",
         "verified": verified["road_connectivity"], "unknown": "whether flagged warnings are real errors"},
        {"fact": "Street names", "mapped": f"{motor.get('named', 0)} of {motor.get('segments', 0)} motor-road segments named",
         "checked": "presence and language tags only", "verified": verified["street_name"],
         "unknown": "correctness of every name; names of unnamed segments"},
        {"fact": "Building footprints", "mapped": f"{feats['buildings']['building_objects']} building objects",
         "checked": "validity, duplicates, overlaps" + (", ML footprint cross-check" if cand else ""),
         "verified": verified["building"], "unknown": "current existence and shape (no permitted current imagery reviewed)"},
        {"fact": "Addresses", "mapped": f"{feats['addresses']['objects_with_addr_housenumber']} objects with addr:housenumber",
         "checked": "presence only", "verified": verified["address"],
         "unknown": "address of every other building; correctness of tagged ones (no official address registry found)"},
        {"fact": "Routing rules (oneway, access, maxspeed, lanes, turn restrictions)",
         "mapped": ", ".join(f"{k} {tp.get(k, 0)}" for k in ROUTING_TAGS) + " (motor-road segments)",
         "checked": "presence only", "verified": verified["routing_rule"],
         "unknown": "all untagged segments: default or unknown cannot be told apart"},
        {"fact": "Places (amenity, shop, ...)", "mapped": json.dumps(feats["place_categories"]["counts_by_key"]),
         "checked": "duplicate proximity check", "verified": verified["place"],
         "unknown": "whether each place exists, is open, or is named correctly"},
    ]


BASELINE = {  # Preliminary Overpass query, 2026-12-07T09:39:20Z (given in the task brief).
    "highway_ways": 812, "named_highway_ways": 266, "building_objects": 15859,
    "addr_housenumber": 296, "addr_housenumber_and_street": 290, "amenity": 734, "shop": 260,
    "tourism": 34, "public_transport": 37, "oneway": 10, "access": 1, "surface": 36,
    "maxspeed": 30, "lanes": 10,
}


def main():
    REPORT.mkdir(exist_ok=True)
    bfeat = json.loads((BUILD / "boundary.geojson").read_text())["features"][0]
    city = shape(bfeat["geometry"])
    rows = build.load_features(city)
    nodes, ways = read_opl(BUILD / "highways.opl")
    restrictions = sum(1 for l in (BUILD / "restrictions.opl").read_text().splitlines() if l.startswith("r"))
    issues = []
    hw = highway_counts(nodes, ways, city)
    topo = topology(nodes, ways, city, issues)
    feats = feature_checks(rows, issues)
    cand_stats, cand = ms_candidates(rows, city)
    reviews = completed_reviews()
    n_tasks = review_tasks(issues, ways, nodes, city)
    manifest = json.loads((ROOT / "data/export/manifest.json").read_text())

    allp = hw["routing_tag_presence"].get("all", {})
    now = {"highway_ways": hw["highway_ways_intersecting_city"],
           "named_highway_ways": sum(c.get("named", 0) for c in hw["by_highway_value"].values()),
           "building_objects": feats["buildings"]["building_objects"],
           "addr_housenumber": feats["addresses"]["objects_with_addr_housenumber"],
           "addr_housenumber_and_street": feats["addresses"]["also_with_addr_street"],
           **{k: feats["place_categories"]["counts_by_key"].get(k, 0)
              for k in ("amenity", "shop", "tourism", "public_transport")},
           **{k: allp.get(k, 0) for k in ROUTING_TAGS}}

    audit = {
        "data_timestamp": manifest["source"]["osmosis_replication_timestamp"],
        "source": manifest["source"]["resolved_url"],
        "boundary": manifest["boundary"],
        "method": "Counts objects whose geometry intersects the city polygon (ways crossing "
                  "the boundary are counted and kept whole). Points must lie inside.",
        "highways": hw,
        "turn_restriction_relations": restrictions,
        "topology": topo,
        "features": feats,
        "ml_candidates": cand_stats,
        "issue_counts": dict(Counter(i["properties"]["check"] for i in issues)),
        "review_tasks": n_tasks,
        "completed_reviews": len(reviews),
        "baseline_2026_12_07": {"note": "Different tool (Overpass area query) and snapshot; "
                                        "differences are reported, not reconciled.",
                                "rows": {k: {"baseline": v, "now": now[k], "diff": now[k] - v}
                                         for k, v in BASELINE.items()}},
        "status": status_table(hw, feats, topo, cand_stats, reviews),
    }
    (REPORT / "audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False))
    fc = lambda f: json.dumps({"type": "FeatureCollection", "features": f}, ensure_ascii=False)
    (REPORT / "review.geojson").write_text(fc(issues))
    (WEB / "review.geojson").write_text(fc(issues))
    (WEB / "candidates.geojson").write_text(fc(cand))
    (ROOT / "data/export/ms_building_candidates.geojson").write_text(fc(cand))
    (REPORT / "audit.md").write_text(render_md(audit))
    append_history(audit)
    print(json.dumps({"issues": audit["issue_counts"], "candidates": len(cand), "tasks": n_tasks}))


def append_history(a):
    """One row per OSM snapshot, so progress on the gaps shows over time."""
    path = REPORT / "history.csv"
    motor = a["highways"]["by_group"].get("motor", {})
    row = {"data_timestamp": a["data_timestamp"],
           "highway_ways": a["highways"]["highway_ways_intersecting_city"],
           "motor_segments_named": motor.get("named", 0), "motor_segments": motor.get("segments", 0),
           "buildings": a["features"]["buildings"]["building_objects"],
           "addr_housenumber": a["features"]["addresses"]["objects_with_addr_housenumber"],
           "place_tags_overlapping": sum(a["features"]["place_categories"]["counts_by_key"].values()),
           "completed_reviews": a["completed_reviews"]}
    rows = list(csv.DictReader(path.open())) if path.exists() else []
    rows = [r for r in rows if r["data_timestamp"] != row["data_timestamp"]] + [row]
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row))
        w.writeheader()
        w.writerows(rows)


def render_md(a):
    t = a["topology"]
    lines = [
        "# Naryn City OSM audit", "",
        f"- Data timestamp (Geofabrik replication): **{a['data_timestamp']}**",
        f"- Source file: {a['source']}",
        f"- Area: OSM relation {a['boundary']['relation']} ({a['boundary']['name']}, "
        f"version {a['boundary']['version']}, last edited {a['boundary']['timestamp']}), "
        f"bounds {a['boundary']['bounds_wgs84']}",
        f"- Method: {a['method']}",
        "- Everything below is OSM content plus automated checks. None of it is ground truth.",
        "",
        "## What is mapped, checked, verified, unknown", "",
        "| Fact | Mapped (in OSM) | Checked (automated) | Verified (independent) | Unknown |",
        "|---|---|---|---|---|",
        *[f"| {s['fact']} | {s['mapped']} | {s['checked']} | {s['verified']} | {s['unknown']} |" for s in a["status"]],
        "", f"Completed independent reviews on file: {a['completed_reviews']}. "
            "Verified counts come only from reviews/completed.csv.", "",
        "## Road segments by class", "",
        "OSM ways are segments. A street is often several ways, so these are not street counts.", "",
        "| Group | Segments | Named | Unnamed |", "|---|---|---|---|",
        *[f"| {g} | {c.get('segments', 0)} | {c.get('named', 0)} | {c.get('unnamed', 0)} |"
          for g, c in a["highways"]["by_group"].items()],
        "", "| highway= | Segments | Named | Unnamed |", "|---|---|---|---|",
        *[f"| {h} | {c.get('segments', 0)} | {c.get('named', 0)} | {c.get('unnamed', 0)} |"
          for h, c in a["highways"]["by_highway_value"].items()],
        "", "## Routing-relevant tags (presence only)", "",
        "A missing tag can mean the OSM default applies (e.g. two-way) or that nobody recorded it. "
        "The data cannot tell these apart.", "",
        "| Group | " + " | ".join(ROUTING_TAGS) + " |", "|---" * (len(ROUTING_TAGS) + 1) + "|",
        *[f"| {g} | " + " | ".join(str(c.get(k, 0)) for k in ROUTING_TAGS) + " |"
          for g, c in a["highways"]["routing_tag_presence"].items()],
        f"\nTurn restriction relations in extract: {a['turn_restriction_relations']}", "",
        "## Road topology", "",
        f"Graph: {t['graph']}.", "",
        f"- Drivable ways in extract: {t['drivable_ways_in_extract']} "
        f"({t['drivable_ways_intersecting_city']} intersect the city)",
        f"- Connected components: {t['components']}; largest holds {t['largest_component_ways']} ways; "
        f"{t['ways_outside_largest_component']} ways sit outside it",
        f"- Dead-end nodes: {t['dead_end_nodes']}",
        f"- Crossings without shared node (same level): {t['crossings_without_junction']}",
        f"- Duplicate highway way groups: {t['duplicate_highway_way_groups']}",
        f"- Self-intersecting roads: {t['self_intersecting_roads']}",
        "- A dead end is often correct (cul-de-sac, yard). Ends near the boundary are where the "
        "city clip meets roads leaving town; they are counted, not flagged.", "",
        "## Buildings, addresses, places", "",
        f"- Buildings: {a['features']['buildings']}",
        f"- Addresses: {a['features']['addresses']}",
        f"- Place categories: {a['features']['place_categories']}",
        f"- Language tags on named objects: {a['features']['language_tags_all_named_objects']}",
        f"- Road language tags: {a['highways']['road_language_tags']}",
        "- Translated and transliterated names are unverified unless a review confirms them.",
        f"- Objects with fixme: {a['features']['objects_with_fixme']}", "",
        "## Machine learning building candidates", "",
    ]
    if a["ml_candidates"]:
        m = a["ml_candidates"]
        lines += [f"- Source: Microsoft Global ML Building Footprints, {m['source']['source_url']} "
                  f"(CDLA Permissive 2.0, retrieved {m['source']['retrieved_utc']})",
                  f"- ML footprints intersecting city: {m['ms_footprints_intersecting_city']}",
                  f"- ML footprints touching no OSM building (candidates): {m['ms_without_any_osm_building']}",
                  f"- OSM buildings in city touching no ML footprint: {m['osm_buildings_in_city_without_any_ms_footprint']}",
                  f"- {m['note']}"]
    else:
        lines += ["- Not run: data/source/ms not downloaded."]
    lines += ["", "## Automated warnings (report/review.geojson)", "",
              "All are unreviewed automated warnings, not confirmed errors.", "",
              "| Check | Count |", "|---|---|",
              *[f"| {k} | {v} |" for k, v in sorted(a["issue_counts"].items())],
              f"\nReview tasks generated: {a['review_tasks']} (report/review_tasks.csv)", "",
              "## Comparison with the 2026-12-07 preliminary counts", "",
              a["baseline_2026_12_07"]["note"], "",
              "| Measure | 2026-12-07 Overpass | This build | Diff |", "|---|---|---|---|",
              *[f"| {k} | {v['baseline']} | {v['now']} | {v['diff']:+d} |"
                for k, v in a["baseline_2026_12_07"]["rows"].items()], ""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
