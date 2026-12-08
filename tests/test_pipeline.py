"""Pipeline tests. Unit tests use synthetic data with seeded faults; data tests read the
current build (run scripts/build.py and scripts/audit.py first). No counts from an old
snapshot are hard-coded: data tests check internal consistency and loose sanity floors."""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box, shape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audit  # noqa: E402
import build  # noqa: E402

OSM_ID = re.compile(r"^[nwr]\d+$")


def test_osm_id_maps_osmium_area_ids_back():
    assert build.osm_id("n5") == "n5"
    assert build.osm_id("w7") == "w7"
    assert build.osm_id("a14") == "w7"
    assert build.osm_id("a15") == "r7"


def test_load_features_keeps_one_row_per_object(tmp_path):
    sq = [  # closed building way exported twice; closed road loop exported twice
        {"type": "Feature", "id": "w1", "properties": {"building": "yes"},
         "geometry": {"type": "LineString", "coordinates": [[0, 0], [0, 1], [1, 1], [0, 0]]}},
        {"type": "Feature", "id": "a2", "properties": {"building": "yes"},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}},
        {"type": "Feature", "id": "w3", "properties": {"highway": "residential"},
         "geometry": {"type": "LineString", "coordinates": [[0, 0], [0, 2], [2, 2], [0, 0]]}},
        {"type": "Feature", "id": "a6", "properties": {"highway": "residential"},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 2], [2, 2], [0, 0]]]}},
    ]
    p = tmp_path / "x.geojsonseq"
    p.write_text("".join("\x1e" + json.dumps(f) + "\n" for f in sq))
    rows = build.load_features(box(-5, -5, 5, 5), p)
    got = sorted((r["osm_id"], r["geometry"].geom_type) for r in rows)
    assert got == [("w1", "Polygon"), ("w3", "LineString")]


def test_topology_finds_seeded_faults():
    # A: 1-2-3 straight road. E shares node 2 (good junction, control).
    # B: crosses A with no shared node. D: ends ~2 m short of A. C: far away island.
    d = 1 / 111000  # about 1 m of latitude
    nodes = {1: (76.0, 41.43), 2: (76.001, 41.43), 3: (76.002, 41.43),
             4: (76.0015, 41.4295), 5: (76.0015, 41.4305),
             6: (76.005, 41.4302), 7: (76.006, 41.4302),
             8: (76.0005, 41.4295), 9: (76.0005, 41.43 - 2 * d),
             10: (76.001, 41.4310)}
    res = {"highway": "residential"}
    ways = [(1, res, [1, 2, 3]), (2, res, [4, 5]), (3, res, [6, 7]), (4, res, [8, 9]),
            (5, res, [2, 10]), (6, res, [2, 10])]
    city = box(75.99, 41.42, 76.02, 41.44)
    issues = []
    t = audit.topology(nodes, ways, city, issues)
    checks = [i["properties"]["check"] for i in issues]
    assert t["components"] == 4  # A+E+dup, B, C, D
    assert checks.count("crossing_without_junction") == 1
    assert "almost_junction" in checks and any("n9" in i["properties"]["osm_ids"] for i in issues)
    assert checks.count("duplicate_highway_way") == 1  # ways 5 and 6
    assert checks.count("disconnected_road_component") == 3
    # control: the real junction at node 2 is never reported
    assert not any("n2" in i["properties"]["osm_ids"].split(",") for i in issues)


def test_topology_respects_bridges():
    nodes = {1: (76.0, 41.43), 2: (76.002, 41.43), 3: (76.001, 41.429), 4: (76.001, 41.431)}
    ways = [(1, {"highway": "primary"}, [1, 2]),
            (2, {"highway": "primary", "bridge": "yes", "layer": "1"}, [3, 4])]
    issues = []
    audit.topology(nodes, ways, box(75.9, 41.4, 76.1, 41.5), issues)
    assert not [i for i in issues if i["properties"]["check"] == "crossing_without_junction"]


# ---------- tests on the current build ----------

def _need(path):
    if not path.exists():
        pytest.fail(f"{path} missing: run scripts/fetch.sh, build.py, audit.py first")
    return path


@pytest.fixture(scope="module")
def manifest():
    return json.loads(_need(ROOT / "data/export/manifest.json").read_text())


@pytest.fixture(scope="module")
def report():
    return json.loads(_need(ROOT / "report/audit.json").read_text())


@pytest.fixture(scope="module")
def city():
    f = json.loads(_need(ROOT / "data/build/boundary.geojson").read_text())["features"][0]
    return f, shape(f["geometry"])


def test_boundary_is_naryn_city(city):
    f, g = city
    p = f["properties"]
    assert p["boundary"] == "administrative" and p["name:en"] == "Naryn City"
    assert p["wikidata"] == "Q311946"
    assert g.is_valid
    lon, lat = g.centroid.x, g.centroid.y
    assert 75.8 < lon < 76.2 and 41.3 < lat < 41.6  # Naryn, not some other Naryn


def test_provenance_recorded(manifest):
    s = manifest["source"]
    assert re.match(r"\d{4}-\d\d-\d\dT", s["osmosis_replication_timestamp"])
    assert re.fullmatch(r"[0-9a-f]{32}", s["md5"])
    assert s["resolved_url"].startswith("https://download.geofabrik.de/")
    assert "ODbL" in manifest["license"]


def test_gpkg_layers_match_manifest(manifest):
    for name, n in manifest["layers"].items():
        df = gpd.read_file(ROOT / "data/export/naryn.gpkg", layer=name)
        assert len(df) == n, name
        assert df.crs.to_epsg() == 4326


def test_every_feature_traces_to_osm_and_stays_near_city(manifest, city):
    _, g = city
    near = g.buffer(0.2)  # about 15 to 20 km: complete ways may leave the city, not the region
    for name in ("roads", "buildings", "pois", "addresses"):
        df = gpd.read_file(ROOT / "data/export/naryn.gpkg", layer=name)
        assert df["osm_id"].map(lambda s: bool(OSM_ID.match(s))).all(), name
        assert df.geometry.within(near).all(), name
        assert df["in_city"].mean() > 0.95, name
        assert (df[df["in_city"]].geometry.intersects(g)).all(), name


def test_sanity_floors(report, manifest):
    # Loose floors: catch an empty or broken filter, not a particular snapshot.
    assert report["highways"]["highway_ways_intersecting_city"] > 100
    assert report["features"]["buildings"]["building_objects"] > 1000
    assert manifest["layers"]["roads"] <= report["highways"]["highway_ways_intersecting_city"] + 50


def test_report_counts_are_consistent(report):
    hw = report["highways"]
    total = 0
    for h, c in hw["by_highway_value"].items():
        assert c.get("named", 0) + c.get("unnamed", 0) == c["segments"], h
        total += c["segments"]
    assert total == hw["highway_ways_intersecting_city"]
    assert sum(g["segments"] for g in hw["by_group"].values()) == total
    t = report["topology"]
    assert t["largest_component_ways"] + t["ways_outside_largest_component"] == t["drivable_ways_in_extract"]
    d = t["dead_end_nodes"]
    assert d["near_or_outside_boundary"] + d["almost_junction"] + d["plain"] == d["total"]
    a = report["features"]["addresses"]
    assert a["also_with_addr_street"] <= a["objects_with_addr_housenumber"]


def test_nothing_is_verified_without_a_review_record(report):
    reviews = ROOT / "reviews/completed.csv"
    if not reviews.exists():
        assert report["completed_reviews"] == 0
        assert all(s["verified"] == 0 for s in report["status"])


def test_review_layer_is_marked_unreviewed():
    fc = json.loads(_need(ROOT / "report/review.geojson").read_text())
    for f in fc["features"]:
        assert f["properties"]["status"] == "automated warning, not reviewed"
        assert all(OSM_ID.match(x) for x in f["properties"]["osm_ids"].split(","))
    cand = json.loads(_need(ROOT / "web/data/candidates.geojson").read_text())
    assert all(f["properties"]["status"] == "candidate, not reviewed" for f in cand["features"])


def test_web_has_no_remote_runtime_urls():
    src = "".join((ROOT / "web" / f).read_text() for f in ("index.html", "app.js", "benchmark.html", "benchmark.js"))
    # Only plain <a href> links may point off-site (attribution, and the benchmark's
    # links that a person opens in a new tab); the browser test proves nothing is fetched.
    for url in re.findall(r"https?://[^\s'\"<>)`$]+", src):
        assert url.startswith(("https://www.openstreetmap.org/", "https://maplibre.org/",
                               "https://2gis.kg/naryn", "https://yandex.ru/maps/", "https://www.mapillary.com/app/")), url


def test_every_label_character_has_a_local_glyph_range():
    glyphs = ROOT / "web/vendor/glyphs/Klokantech Noto Sans Regular"
    for layer in ("roads", "pois"):
        for f in json.loads((ROOT / f"web/data/{layer}.geojson").read_text())["features"]:
            for ch in f["properties"].get("name") or "":
                start = ord(ch) // 256 * 256
                assert (glyphs / f"{start}-{start + 255}.pbf").exists(), (ch, hex(ord(ch)), layer)


def test_benchmark_sample_is_traceable_and_complete():
    b = json.loads(_need(ROOT / "web/data/benchmark.json").read_text())
    cats = [i["category"] for i in b["items"]]
    assert {c: cats.count(c) for c in set(cats)} == {"street_name": 20, "place": 15, "address": 15, "area_count": 10}
    for i in b["items"]:
        assert i["osm_id"] is None if i["category"] == "area_count" else OSM_ID.match(i["osm_id"])
        assert 75.8 < i["lon"] < 76.2 and 41.3 < i["lat"] < 41.6
    assert len({i["ours"] for i in b["items"] if i["category"] == "street_name"}) == 20  # distinct streets


def test_field_plan_uses_only_osm_names_and_adds_up():
    roads = gpd.read_file(ROOT / "data/export/naryn.gpkg", layer="roads")
    bld = gpd.read_file(ROOT / "data/export/naryn.gpkg", layer="buildings")
    osm_names = set(roads["name"].dropna()) | set(bld["addr:street"].dropna())
    fr = json.loads(_need(ROOT / "web/data/field_roads.geojson").read_text())["features"]
    for f in fr:
        p = f["properties"]
        assert OSM_ID.match(p["osm_id"])
        for quoted in re.findall(r"'([^']+)'", p["hint"]):
            assert quoted in osm_names, quoted  # a hint never comes from outside OSM
    names = roads.set_index("osm_id")["name"]
    assert names.loc[[f["properties"]["osm_id"] for f in fr]].isna().all()  # only unnamed roads are tasks
    cells = json.loads(_need(ROOT / "web/data/field_cells.geojson").read_text())["features"]
    ranks = [c["properties"]["rank"] for c in cells]
    assert ranks == list(range(1, len(cells) + 1))
    tasks = [c["properties"]["tasks"] for c in cells]
    assert tasks == sorted(tasks, reverse=True)
    for c in cells:
        p = c["properties"]
        assert p["tasks"] == p["unnamed_roads"] + p["unnamed_places"] + p["buildings_no_address"]
