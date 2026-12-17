"""Prepare the Bao'an model in the frozen MATLAB local metric frame."""

import collections
import csv
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import shapely as sh
from shapely import LineString, Point, Polygon, box

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parents[1] / "LBS_reproduction/lbs_handover/data"
lbs = json.loads((ROOT / "inputs/lbs.json").read_text())
mp = json.loads((DATA / "baoan_map2d.json").read_text())
assert all(mp[k] == lbs[k] for k in ["lat0", "lon0"])
osm = ET.parse(DATA / "baoan.osm")
nodes = {
    n.get("id"): (
        (float(n.get("lon")) - mp["lon0"]) * mp["mlon"],
        (float(n.get("lat")) - mp["lat0"]) * mp["mlat"],
    )
    for n in osm.findall("node")
}


def tags(w):
    return {i.get("k"): i.get("v") for i in w.findall("tag")}


ways = {
    w.get("id"): ([nodes[i.get("ref")] for i in w.findall("nd")], tags(w))
    for w in osm.findall("way")
}


def pieces(g):
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        if g.area > 0.01:
            yield sh.orient_polygons(g)
    elif hasattr(g, "geoms"):
        for p in g.geoms:
            yield from pieces(p)


def clean(g):
    return sh.set_precision(sh.make_valid(g), 0.001)


def structures():
    lookup = {tuple(zip(b["x"], b["y"])): (i + 1, b) for i, b in enumerate(mp["buildings"])}
    assert len(lookup) == 43
    for wid, (xy, t) in ways.items():
        if "building" not in t:
            continue
        i, b = lookup.pop(tuple(xy))
        src = "height" if "height" in t else "levels" if "building:levels" in t else "LBS_default"
        yield (wid, i, t, b["h"], src, clean(Polygon(xy)))
    assert not lookup
    for o in osm.findall("relation"):
        t = tags(o)
        if t.get("building") != "stadium":
            continue
        (outside,) = [
            ways[w.get("ref")][0] for w in o.findall("member") if w.get("role") == "outer"
        ]
        holes = [ways[w.get("ref")][0] for w in o.findall("member") if w.get("role") == "inner"]
        yield (
            "r" + o.get("id"),
            None,
            t,
            float(t.get("height", 3.2)),
            "height" if "height" in t else "levels",
            clean(Polygon(outside, holes)),
        )


BOUNDS = (-470, -420, 470, 420)
tile = box(*BOUNDS)


# The same horizontal frame applies to the preview, the PLYs and the devices.
def rings(g):
    return [list(r.coords)[:-1] for r in [g.exterior, *g.interiors]]


def facets(g):
    return [
        list(sh.orient_polygons(t).exterior.coords)[:3]
        for t in sh.constrained_delaunay_triangles(g).geoms
    ]


def footprint(g):
    return dict(rings=rings(g), tri=facets(g))


def main():
    import random

    rng = random.Random(42)
    data = dict(
        bounds=BOUNDS,
        buildings=[],
        layers=[],
        trees=[],
        paint=[],
        routes=lbs["routes"],
        sites=lbs["sites"],
    )
    shapes = []
    inventory = []
    for wid, i, t, h, src, g in structures():
        reason = "included"
        if t.get("location") == "underground":
            reason = "underground"
        if t["building"] == "roof":
            reason = "open_canopy"
        b = clean(g.intersection(tile))
        inventory.append(
            [
                wid,
                i,
                t.get("name", ""),
                t["building"],
                h,
                src,
                reason,
                int(not tile.covers(g)),
                round(b.area, 2),
            ]
        )
        if reason != "included":
            continue
        for p in pieces(b):
            shapes.append(p)
            data["buildings"].append(
                dict(
                    id=wid,
                    label=t.get("name", ""),
                    kind=t["building"],
                    h=h,
                    source=src,
                    **footprint(p),
                )
            )
    with (ROOT / "inputs/buildings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "osm_id",
                "lbs_index",
                "name",
                "type",
                "height_m",
                "height_source",
                "status",
                "clipped",
                "area_m2",
            ]
        )
        w.writerows(inventory)
    union = sh.union_all(shapes)
    for j, p in enumerate(lbs["sites"]):
        assert not union.covers(Point(p[:2])), ("station", j + 1)
    routes = [LineString([q[1:] for q in r]) for r in lbs["routes"]]
    assert not any(union.intersects(r) for r in routes)

    def layer(label, g, z):
        ts = [t for part in pieces(clean(g.intersection(tile))) for t in facets(part)]
        if ts:
            data["layers"].append([label, z, ts])

    roads = []
    walks = []
    green = []
    fields = []
    marked = []
    for wid, (xy, t) in ways.items():
        line = LineString(xy)
        road = t.get("highway")
        if t.get("tunnel") == "yes" or int(t.get("layer", "0")) < 0:
            continue
        if road:
            width = {
                "primary": 13,
                "secondary": 11,
                "tertiary": 10,
                "primary_link": 6,
                "secondary_link": 6,
                "service": 4,
                "pedestrian": 4,
            }.get(road, 2.1)
            (roads if width >= 4 and road != "pedestrian" else walks).append(
                line.buffer(width / 2, quad_segs=3)
            )
            if width >= 10:
                marked.append(line)
        if xy[0] != xy[-1] or len(xy) < 4:
            continue
        g = clean(Polygon(xy))
        if (
            t.get("natural") == "wood"
            or t.get("landuse") in ("grass", "forest", "flowerbed")
            or t.get("leisure") == "garden"
        ):
            green.append(g)
        if t.get("leisure") == "pitch":
            fields.append((g, t.get("sport")))
    asphalt = sh.union_all(roads)
    layer("Park", sh.union_all(green), 0.04)
    layer("Paths", sh.union_all(walks), 0.06)
    layer("Kerbs", asphalt.buffer(1.65, quad_segs=2), 0.08)
    layer("Asphalt", asphalt, 0.1)
    for line in marked:
        for d in range(1, int(line.length) - 4, 10):
            a = line.interpolate(d)
            b = line.interpolate(d + 4.5)
            if tile.contains(a) and tile.contains(b):
                data["paint"].append(["Stripe", 0.24, [a.coords[0], b.coords[0]]])
    for g, sport in fields:
        layer("Court" if sport == "basketball" else "Field", g, 0.14)
        if g.geom_type != "Polygon" or not tile.contains(g):
            continue
        data["paint"].append(["Stripe", 0.3, list(g.exterior.coords)])
        if sport == "soccer":
            pts = list(g.minimum_rotated_rectangle.exterior.coords)[:4]
            if math.dist(*pts[:2]) < math.dist(*pts[1:3]):
                pts = pts[1:] + pts[:1]

            def loc(a, b, pts=pts):
                return [
                    pts[0][k] + (pts[1][k] - pts[0][k]) * a + (pts[3][k] - pts[0][k]) * b
                    for k in (0, 1)
                ]

            data["paint"].append(["Stripe", 0.4, [loc(0.5, 0), loc(0.5, 1)]])
            data["paint"].append(
                [
                    "Stripe",
                    0.4,
                    list(g.centroid.buffer(math.dist(*pts[:2]) * 0.084).exterior.coords),
                ]
            )
            for u, v in [(0, 0.15), (1, 0.85)]:
                data["paint"].append(
                    ["Stripe", 0.4, [loc(u, 0.22), loc(v, 0.22), loc(v, 0.78), loc(u, 0.78)]]
                )
    avoid = sh.union_all([union.buffer(3), asphalt.buffer(2), *[g.buffer(1) for g, s in fields]])
    sh.prepare(avoid)
    # Explanatory planting only. No trees, route markings or station icons in RF meshes.
    for line in marked:
        for side in (-1, 1):
            for d in range(4, int(line.length), 12):
                a = line.interpolate(d)
                b = line.interpolate(d + 1)
                theta = math.atan2(b.y - a.y, b.x - a.x)
                x = a.x - side * 9 * math.sin(theta)
                y = a.y + side * 9 * math.cos(theta)
                if tile.buffer(-4).contains(Point(x, y)) and not avoid.contains(Point(x, y)):
                    data["trees"].append([x, y, rng.uniform(1.5, 2.7)])
    for polygon in green:
        x1, y1, x2, y2 = polygon.bounds
        for _ in range(min(800, int(polygon.area / 70))):
            p = Point(rng.uniform(x1, x2), rng.uniform(y1, y2))
            if tile.contains(p) and polygon.contains(p) and not avoid.contains(p):
                data["trees"].append([p.x, p.y, rng.uniform(1.8, 3.5)])
    clearances = [r.distance(union) for r in routes]
    meta = {
        "map_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [DATA / "baoan.osm", DATA / "baoan_map2d.json", ROOT / "inputs/lbs.json"]
        },
        "included": len(shapes),
        "types": dict(collections.Counter(b["source"] for b in data["buildings"])),
        "bounds": BOUNDS,
        "route_clearance_m": [round(d, 3) for d in clearances],
        "site_clearance_m": [round(union.distance(Point(p[:2])), 3) for p in lbs["sites"]],
        "footprints_union_m2": union.area,
        "route_samples": list(map(len, lbs["routes"])),
    }
    (ROOT / "inputs/geometry.json").write_text(json.dumps(data, separators=(",", ":")))
    (ROOT / "results/map_check.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta)


if __name__ == "__main__":
    main()
