"""Citywide field plan: where a walk fixes the most gaps per hour.

Run: uv run python scripts/fieldwork.py   (after build.py)
Writes web/data/field_cells.geojson, web/data/field_roads.geojson, report/field_plan.csv.

Gaps counted per 300 m cell (only OSM data is used, nothing from 2GIS or Yandex):
- unnamed car-road segments            -> read the street sign
- named-less places (shop=*, amenity=*) -> read the shop sign
- buildings >= 50 m2 with no address    -> read the house number plate
Name HINTS come from OSM itself (a straight continuation of a named road, or the
addr:street of buildings next to it). A hint is a question to check on the sign,
never a value to enter without seeing it.
"""
import csv
import math
from collections import Counter

import geopandas as gpd
import shapely
from shapely.geometry import box

import build

CELL_M = 300
MAIN_BUILDING_M2 = 50  # ponytail: heuristic to skip sheds; Naryn yards have many outbuildings
NON_CAR = ["footway", "path", "steps", "track", "service", "construction", "pedestrian", "cycleway"]


def bearing(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180


def name_hints(roads, buildings_m):
    """For each unnamed segment: a named road continuing straight from its end, and the
    most common addr:street of addressed buildings within 30 m."""
    named = roads[roads["name"].notna()]
    ends = {}
    for _, r in named.iterrows():
        c = list(r.geometry.coords)
        for end, nxt in ((c[0], c[1]), (c[-1], c[-2])):
            ends.setdefault((round(end[0], 7), round(end[1], 7)), []).append((r["name"], bearing(end, nxt)))
    addr = buildings_m[buildings_m["addr:street"].notna()]
    tree = shapely.STRtree(addr.geometry.values)
    out = []
    for _, r in roads[roads["name"].isna()].iterrows():
        c = list(r.geometry.coords)
        cont = Counter()
        for end, nxt in ((c[0], c[1]), (c[-1], c[-2])):
            b = bearing(end, nxt)
            for name, nb in ends.get((round(end[0], 7), round(end[1], 7)), []):
                if min(abs(b - nb), 180 - abs(b - nb)) < 20:
                    cont[name] += 1
        near = Counter(addr.iloc[i]["addr:street"]
                       for i in tree.query(r.geom_m.buffer(30), predicate="intersects"))
        hints = []
        if cont:
            hints.append(f"continues straight from named road '{cont.most_common(1)[0][0]}'")
        if near:
            n, k = near.most_common(1)[0]
            hints.append(f"{k} building(s) within 30 m have addr:street='{n}'")
        out.append("; ".join(hints) or "no hint in OSM")
    return out


def main():
    g = build.EXPORT / "naryn.gpkg"
    city = gpd.read_file(g, layer="boundary").to_crs(32643).geometry.iloc[0]
    roads = gpd.read_file(g, layer="roads")
    roads = roads[roads.in_city & ~roads.highway.isin(NON_CAR)].copy()
    roads["geom_m"] = roads.to_crs(32643).geometry
    bld = gpd.read_file(g, layer="buildings")
    bld = bld[bld.in_city].to_crs(32643)
    pois = gpd.read_file(g, layer="pois")
    pois = pois[pois.in_city].to_crs(32643)
    addrs = gpd.read_file(g, layer="addresses").to_crs(32643)

    # A building counts as addressed if it has addr:housenumber or holds an address point.
    tagged = bld["addr:housenumber"].notna()
    holds = bld.geometry.apply(lambda _: False)
    hit = gpd.sjoin(bld[["geometry"]], addrs[["geometry"]], predicate="contains")
    holds.loc[hit.index.unique()] = True
    bld["needs_address"] = (~tagged & ~holds) & (bld.area >= MAIN_BUILDING_M2)

    unnamed = roads[roads["name"].isna()].copy()
    unnamed["hint"] = name_hints(roads, bld)
    unnamed["length_m"] = unnamed["geom_m"].length.round()

    x0, y0, x1, y1 = city.bounds
    cells = []
    for i, x in enumerate(range(int(x0), int(x1) + CELL_M, CELL_M)):
        for j, y in enumerate(range(int(y0), int(y1) + CELL_M, CELL_M)):
            c = box(x, y, x + CELL_M, y + CELL_M)
            if c.intersects(city):
                cells.append({"cell": f"{i}-{j}", "geometry": c})
    cells = gpd.GeoDataFrame(cells, crs=32643)

    def count(df, col=None):
        pts = df.copy()
        pts["geometry"] = pts.geometry.representative_point() if col is None else pts[col].interpolate(0.5, normalized=True)
        pts = pts.set_geometry("geometry").set_crs(32643, allow_override=True)
        return gpd.sjoin(pts[["geometry"]], cells, predicate="within").groupby("index_right").size()

    cells["unnamed_roads"] = count(unnamed, "geom_m").reindex(cells.index, fill_value=0)
    cells["unnamed_places"] = count(pois[pois["name"].isna()]).reindex(cells.index, fill_value=0)
    cells["buildings_no_address"] = count(bld[bld.needs_address]).reindex(cells.index, fill_value=0)
    cells["tasks"] = cells.unnamed_roads + cells.unnamed_places + cells.buildings_no_address
    cells = cells[cells.tasks > 0].sort_values("tasks", ascending=False).reset_index(drop=True)
    cells["rank"] = cells.index + 1

    cells_w = cells.to_crs(4326)
    cells_w.to_file(build.WEB / "field_cells.geojson", driver="GeoJSON")
    roads_w = unnamed.drop(columns=["geom_m", "tags"]).to_crs(4326)
    roads_w[["osm_id", "highway", "hint", "length_m", "geometry"]].to_file(
        build.WEB / "field_roads.geojson", driver="GeoJSON")

    with (build.ROOT / "report/field_plan.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rank", "cell", "lat", "lon", "tasks", "unnamed_roads", "unnamed_places",
                    "buildings_no_address", "phone_map"])
        for _, c in cells_w.iterrows():
            p = c.geometry.centroid
            w.writerow([c["rank"], c.cell, round(p.y, 6), round(p.x, 6), c.tasks, c.unnamed_roads,
                        c.unnamed_places, c.buildings_no_address, f"geo:{p.y:.6f},{p.x:.6f}"])
    with (build.ROOT / "report/field_roads.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["osm_id", "highway", "length_m", "hint_to_confirm_on_sign", "osm_edit_link"])
        for _, r in unnamed.sort_values("length_m", ascending=False).iterrows():
            w.writerow([r.osm_id, r.highway, int(r.length_m), r.hint,
                        f"https://www.openstreetmap.org/edit?way={r.osm_id[1:]}"])

    top = cells.head(10)
    print({"cells": len(cells), "tasks": int(cells.tasks.sum()),
           "top10_share": round(top.tasks.sum() / cells.tasks.sum(), 3),
           "unnamed_roads": len(unnamed), "with_hint": int((unnamed.hint != "no hint in OSM").sum()),
           "buildings_no_address": int(bld.needs_address.sum()),
           "unnamed_places": int(pois["name"].isna().sum())})


if __name__ == "__main__":
    main()
