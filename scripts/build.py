"""Extract Naryn City from the Kyrgyzstan PBF and export GeoPackage + GeoJSON layers.

Run: uv run python scripts/build.py   (after scripts/fetch.sh)
Every exported feature keeps its OSM id (e.g. w123), version and timestamp,
plus all OSM tags as JSON in `tags`, so it can be traced back to OSM.
"""
import datetime
import json
import subprocess
from pathlib import Path

import geopandas as gpd
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/source/kyrgyzstan.osm.pbf"
BUILD = ROOT / "data/build"
EXPORT = ROOT / "data/export"
WEB = ROOT / "web/data"
RELATION = "r15577641"

POI_KEYS = ["amenity", "shop", "tourism", "public_transport", "office",
            "healthcare", "leisure", "craft", "historic"]
NAME_KEYS = ["name", "name:ky", "name:ru", "name:en"]
ROAD_KEYS = ["highway", *NAME_KEYS, "ref", "oneway", "access", "surface",
             "maxspeed", "lanes", "bridge", "tunnel", "layer", "junction"]
ADDR_KEYS = ["addr:street", "addr:housenumber"]
DETAIL_KEYS = ["opening_hours", "phone", "contact:phone", "website", "cuisine"]
LAND_KEYS = ["landuse", "leisure", "natural", "water", "name"]
# Place groups for the category buttons. First match wins; everything else is "other".
GROUPS = [
    ("food", "amenity", {"cafe", "restaurant", "fast_food", "bar", "pub", "food_court", "canteen"}),
    ("health", "amenity", {"pharmacy", "hospital", "clinic", "doctors", "dentist"}),
    ("health", "healthcare", None),
    ("education", "amenity", {"school", "kindergarten", "college", "university", "library"}),
    ("money", "amenity", {"bank", "atm", "bureau_de_change", "payment_terminal"}),
    ("transport", "amenity", {"bus_station", "fuel", "taxi", "car_wash", "parking"}),
    ("transport", "public_transport", None),
    ("hotels", "tourism", {"hotel", "guest_house", "hostel", "motel", "apartment"}),
    ("government", "amenity", {"townhall", "police", "post_office", "courthouse", "fire_station"}),
    ("government", "office", {"government"}),
    ("worship", "amenity", {"place_of_worship"}),
    ("shops", "shop", None),
    ("utilities", "amenity", {"waste_disposal", "water_point", "drinking_water", "toilets",
                              "waste_basket", "recycling", "public_bath"}),
    ("leisure", "leisure", None),
    ("leisure", "historic", None),
    ("leisure", "tourism", None),
]


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)
    return " ".join(cmd)


def boundary():
    """Confirm relation 15577641 is still Naryn City and write its polygon."""
    rel = BUILD / "boundary_rel.osm.pbf"
    run(["osmium", "getid", "-r", "-O", "-o", str(rel), str(SRC), RELATION])
    out = BUILD / "boundary.geojson"
    run(["osmium", "export", "-O", "-f", "geojson", "-a", "type,id,version,timestamp",
         "-o", str(out), str(rel)])
    polys = [f for f in json.loads(out.read_text())["features"]
             if f["geometry"]["type"].endswith("Polygon")]
    assert len(polys) == 1, f"expected 1 boundary polygon, got {len(polys)}"
    p = polys[0]["properties"]
    # Stop the build if the relation no longer describes Naryn City.
    assert p.get("boundary") == "administrative", p
    assert p.get("name:en") == "Naryn City" and p.get("wikidata") == "Q311946", p
    out.write_text(json.dumps({"type": "FeatureCollection", "features": polys}))
    geom = shape(polys[0]["geometry"])
    assert geom.is_valid
    return polys[0], geom


def extract():
    pbf = BUILD / "naryn.osm.pbf"
    # smart = complete ways (roads crossing the boundary stay whole) + complete multipolygons.
    cmd = run(["osmium", "extract", "-O", "-s", "smart", "--set-bounds",
               "-p", str(BUILD / "boundary.geojson"), "-o", str(pbf), str(SRC)])
    seq = BUILD / "naryn.geojsonseq"
    run(["osmium", "export", "-O", "-f", "geojsonseq", "-u", "type_id",
         "-a", "version,timestamp", "-o", str(seq), str(pbf)])
    # OPL of highway ways keeps node ids, which the topology audit needs.
    run(["osmium", "tags-filter", "-O", "-f", "opl", "-o", str(BUILD / "highways.opl"),
         str(pbf), "w/highway"])
    run(["osmium", "tags-filter", "-O", "-f", "opl", "-R", "-o",
         str(BUILD / "restrictions.opl"), str(pbf), "r/type=restriction"])
    return cmd


def osm_id(export_id):
    """osmium area ids are a<2*way_id> or a<2*relation_id+1>; map back to real OSM ids."""
    if export_id[0] != "a":
        return export_id
    n = int(export_id[1:])
    return f"w{n // 2}" if n % 2 == 0 else f"r{(n - 1) // 2}"


def iso(ts):
    if isinstance(ts, int):
        return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ts


def load_features(city, path=None):
    """One row per OSM object. osmium export emits a closed way both as a line (w..)
    and as an area (a..); keep the area, except for highways, where the line is the road."""
    feats = []
    # Not splitlines(): it also splits on \x1e, the GeoJSON-seq record separator.
    for line in (path or BUILD / "naryn.geojsonseq").read_text().split("\n"):
        if line.strip("\x1e"):
            feats.append(json.loads(line.lstrip("\x1e")))
    areas = {osm_id(f["id"]) for f in feats if f["id"][0] == "a"}
    rows = []
    for f in feats:
        props = f["properties"]
        tags = {k: v for k, v in props.items() if not k.startswith("@")}
        oid = osm_id(f["id"])
        is_line = f["id"][0] == "w"
        if is_line and oid in areas and "highway" not in tags:
            continue
        if not is_line and f["id"][0] == "a" and "highway" in tags and tags.get("area") != "yes":
            continue  # closed road loop: the line row represents it
        geom = shape(f["geometry"])
        rows.append({
            "osm_id": oid,
            "osm_version": props.get("@version"),
            "osm_timestamp": iso(props.get("@timestamp")),
            "in_city": geom.intersects(city),
            "tags": tags,
            "geometry": geom,
        })
    return rows


def layer(rows, keys, extra=None):
    out = []
    for r in rows:
        rec = {"osm_id": r["osm_id"], "osm_version": r["osm_version"],
               "osm_timestamp": r["osm_timestamp"], "in_city": r["in_city"]}
        for k in keys:
            rec[k] = r["tags"].get(k)
        if extra:
            rec.update(extra(r))
        rec["tags"] = json.dumps(r["tags"], ensure_ascii=False)
        rec["geometry"] = r["geometry"]
        out.append(rec)
    return gpd.GeoDataFrame(out, geometry="geometry", crs="EPSG:4326")


def poi_kind(r):
    t = r["tags"]
    group = next((g for g, k, vals in GROUPS if k in t and (vals is None or t[k] in vals)), "other")
    for k in POI_KEYS:
        if k in t:
            return {"category": k, "kind": t[k], "group": group}
    return {"group": group}


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    EXPORT.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    bfeat, city = boundary()
    extract_cmd = extract()
    rows = load_features(city)

    is_line = lambda r: r["geometry"].geom_type in ("LineString", "MultiLineString")
    roads = layer([r for r in rows if "highway" in r["tags"] and is_line(r)], ROAD_KEYS)
    buildings = layer([r for r in rows if "building" in r["tags"]
                       and r["geometry"].geom_type.endswith("Polygon")],
                      ["building", "name", *ADDR_KEYS])
    pois = layer([r for r in rows if any(k in r["tags"] for k in POI_KEYS)],
                 [*NAME_KEYS, *ADDR_KEYS, *DETAIL_KEYS], poi_kind)
    pois["geometry"] = pois.geometry.representative_point()  # areas shown as points
    addresses = layer([r for r in rows if "addr:housenumber" in r["tags"]], ADDR_KEYS)
    addresses["geometry"] = addresses.geometry.representative_point()
    land = layer([r for r in rows if r["geometry"].geom_type.endswith("Polygon")
                  and "building" not in r["tags"]
                  and any(k in r["tags"] for k in ("landuse", "leisure", "natural", "water"))], LAND_KEYS)
    waterways = layer([r for r in rows if "waterway" in r["tags"]
                       and r["geometry"].geom_type.endswith("LineString")], ["waterway", "name"])
    bnd = gpd.GeoDataFrame([{"osm_id": RELATION, **{k: bfeat["properties"].get(k) for k in NAME_KEYS},
                             "geometry": city}], geometry="geometry", crs="EPSG:4326")

    gpkg = EXPORT / "naryn.gpkg"
    gpkg.unlink(missing_ok=True)
    layers = {"boundary": bnd, "roads": roads, "buildings": buildings,
              "pois": pois, "addresses": addresses, "landcover": land, "waterways": waterways}
    for name, df in layers.items():
        df.to_file(gpkg, layer=name, driver="GPKG")
        df.to_file(EXPORT / f"{name}.geojson", driver="GeoJSON")
        # Web copy: drop the bulky tags column; the GeoPackage keeps it.
        df.drop(columns=["tags"], errors="ignore").to_file(
            WEB / f"{name}.geojson", driver="GeoJSON", COORDINATE_PRECISION=6)

    prov = json.loads((ROOT / "data/source/provenance.json").read_text())
    manifest = {
        "built_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "source": prov,
        "boundary": {"relation": RELATION, "version": bfeat["properties"].get("@version"),
                     "timestamp": iso(bfeat["properties"].get("@timestamp")),
                     "name": bfeat["properties"].get("name"),
                     "name:en": bfeat["properties"].get("name:en"),
                     "bounds_wgs84": [round(v, 6) for v in city.bounds]},
        "extract_command": extract_cmd.replace(str(ROOT) + "/", ""),
        "clipping": "osmium smart strategy: ways crossing the boundary are kept whole "
                    "(in_city marks features intersecting the city polygon); nothing is cut.",
        "output_extent_wgs84": [round(v, 6) for v in roads.total_bounds],
        "layers": {k: len(v) for k, v in layers.items()},
        "license": "Data (c) OpenStreetMap contributors, ODbL 1.0",
    }
    (EXPORT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    (WEB / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(json.dumps(manifest["layers"]))


if __name__ == "__main__":
    main()
