"""Draw a fixed benchmark sample from the current build for manual comparison.

Run: uv run python scripts/benchmark.py   (after build.py)
Writes web/data/benchmark.json. The reviewer opens each spot in 2GIS / Yandex in a
browser and scores it same / different / missing. Their values are never recorded:
Yandex Maps terms 4.6 and the 2GIS licence 5.1.8 forbid copying or bulk extraction,
and OSM forbids copying from proprietary maps.
"""
import json
import math
import random

import geopandas as gpd

import build

SEED = 20261208
N = {"street_name": 20, "place": 15, "address": 15, "area_count": 10}
AREA_RADIUS_M = 50


def variants(r):
    """Other-language names, so a Kyrgyz vs Russian spelling is not scored as different."""
    return " / ".join(f"{k[5:]}: {r[k]}" for k in ("name:ky", "name:ru", "name:en")
                      if isinstance(r.get(k), str) and r[k] != r["name"])


def main():
    gpkg = build.EXPORT / "naryn.gpkg"
    roads = gpd.read_file(gpkg, layer="roads")
    pois = gpd.read_file(gpkg, layer="pois")
    addrs = gpd.read_file(gpkg, layer="addresses")
    bld = gpd.read_file(gpkg, layer="buildings")
    rng = random.Random(SEED)
    items = []

    def add(cat, osm_id, ours, pt, **extra):
        items.append({"id": f"{cat}-{len(items) + 1}", "category": cat, "osm_id": osm_id,
                      "ours": ours, "lon": round(pt.x, 6), "lat": round(pt.y, 6), **extra})

    motor = roads[roads.in_city & roads["name"].notna()
                  & ~roads.highway.isin(["footway", "path", "steps", "track", "service"])]
    by_name = motor.groupby("name").first().reset_index()  # one segment per street name
    for _, r in by_name.sample(min(N["street_name"], len(by_name)), random_state=SEED).iterrows():
        add("street_name", r.osm_id, r["name"], r.geometry.interpolate(0.5, normalized=True),
            also=variants(r))

    named = pois[pois.in_city & pois["name"].notna()]
    for _, r in named.sample(min(N["place"], len(named)), random_state=SEED).iterrows():
        add("place", r.osm_id, f"{r['name']} ({r.category}={r.kind})", r.geometry, also=variants(r))

    a = addrs[addrs.in_city & addrs["addr:street"].notna()]
    for _, r in a.sample(min(N["address"], len(a)), random_state=SEED).iterrows():
        add("address", r.osm_id, f"{r['addr:street']} {r['addr:housenumber']}", r.geometry)

    # Recall probe: around random building centres, how many places does each map show?
    # Only a count is recorded for the other map, never names.
    pts = bld[bld.in_city].geometry.representative_point()
    poi_pts = pois[pois.in_city].geometry
    kx = 111320 * math.cos(math.radians(41.43))
    for i in rng.sample(range(len(pts)), N["area_count"]):
        c = pts.iloc[i]
        d = ((poi_pts.x - c.x) * kx) ** 2 + ((poi_pts.y - c.y) * 110574) ** 2
        ours = int((d <= AREA_RADIUS_M ** 2).sum())
        add("area_count", None, ours, c, radius_m=AREA_RADIUS_M)

    manifest = json.loads((build.EXPORT / "manifest.json").read_text())
    out = {"seed": SEED, "data_timestamp": manifest["source"]["osmosis_replication_timestamp"],
           "items": items}
    (build.WEB / "benchmark.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print({c: sum(i["category"] == c for i in items) for c in N})


if __name__ == "__main__":
    main()
