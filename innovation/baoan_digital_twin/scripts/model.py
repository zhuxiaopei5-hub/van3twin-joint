"""Blender 4.5: create a metric, editable architectural model. Run with -b -P."""

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

R = Path(__file__).resolve().parents[1]
D = json.loads((R / "inputs/geometry.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.unit_settings.system = "METRIC"
s["source"] = "© OpenStreetMap contributors, ODbL | Shenzhen Baoan | LBS local XY in metres"
s["origin_latlon"] = [22.5605, 113.878]
s["axes"] = "X east, Y north, Z up"


def collection(name):
    c = bpy.data.collections.new(name)
    s.collection.children.link(c)
    return c


land = collection("01 | Ground and streets")
built = collection("02 | RF buildings")
decor = collection("03 | Architectural details - visual only")
park = collection("04 | Landscape - visual only")
sites = collection("05 | LBS stations - visual only")
mob = collection("06 | LBS routes - visual only")
rig = collection("07 | Cameras and light")


def color(hexcode):
    return tuple(
        ((int(hexcode[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4)
    ) + (1.0,)


pal = {
    "Base": "b8c9ca",
    "Soil": "d4dfcc",
    "Park": "83b99a",
    "Asphalt": "526675",
    "Paths": "f5eee2",
    "Kerbs": "f4f2e8",
    "Stripe": "fffbde",
    "Field": "47a679",
    "Court": "ce8460",
    "Terra": "c8826c",
    "Facade": "eeeade",
    "Roof": "f9faf5",
    "Podium": "c6d5d9",
    "Glass": "497b90",
    "Steel": "628492",
    "Band": "afc6cd",
    "Roofline": "ffffff",
    "Shade": "2f6d61",
    "Green": "4a9270",
    "Leaf": "80b76a",
    "Trunk": "745744",
    "Signal": "ff5a12",
    "Core": "fff3be",
    "Pin": "0a3051",
    "Route": "ff6027",
    "Track": "109bb0",
    "Violet": "9652cf",
    "Blue": "215def",
}
mat = {}
for k, h in pal.items():
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    m.diffuse_color = color(h)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = color(h)
    bs.inputs["Roughness"].default_value = 0.72
    if k in ["Signal", "Core", "Route", "Track", "Blue", "Violet"]:
        bs.inputs["Emission Color"].default_value = color(h)
        bs.inputs["Emission Strength"].default_value = 0.7
    mat[k] = m


def obj(name, kind, coll):
    o = bpy.data.objects.new(name, kind)
    coll.objects.link(o)
    return o


class Mesh:
    def __init__(self):
        self.points = {}
        self.faces = []

    def face(self, pts):
        inds = [self.points.setdefault(tuple(p), len(self.points)) for p in pts]
        if len(set(inds)) == len(inds):
            self.faces.append(inds)

    def flat(self, t, z):
        self.face([(x, y, z) for x, y in t])

    def finish(self, name, key, coll):
        m = bpy.data.meshes.new(name)
        m.from_pydata(list(self.points), [], self.faces)
        m.materials.append(mat[key])
        m.update()
        return obj(name, m, coll)


def wall(m, a, b, z, h, off=0):
    x, y = a
    u, v = b
    l = math.hypot(y - v, x - u)
    dx = off * (v - y) / l
    dy = off * (x - u) / l
    m.face([(x + dx, y + dy, z), (u + dx, v + dy, z), (u + dx, v + dy, h), (x + dx, y + dy, h)])


def edges(r):
    return zip(r, r[1:] + r[:1])


def lines(name, paths, r, key, coll):
    g = bpy.data.curves.new(name, "CURVE")
    g.dimensions = "3D"
    g.bevel_depth = r
    g.bevel_resolution = 1
    g.resolution_u = 1
    g.use_fill_caps = True
    for pp in paths:
        spl = g.splines.new("POLY")
        spl.points.add(len(pp) - 1)
        for point, p in zip(spl.points, pp):
            point.co = (*p, 1)
    g.materials.append(mat[key])
    return obj(name, g, coll)


x1, y1, x2, y2 = D["bounds"]
base = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
m = Mesh()
m.flat(base, 0)
o = m.finish("Ground", "Soil", land)
o["rf"] = "ground"
m = Mesh()
m.flat(base[::-1], -11)
for a, b in edges(base):
    wall(m, a, b, -11, 0)
m.finish("Plinth", "Base", land)
for j, (key, z, ts) in enumerate(D["layers"]):
    m = Mesh()
    for t in ts:
        m.flat(t, z)
    m.finish(key + " %02d" % j, key, land)
for w in (0.24, 0.3, 0.4):
    lines(
        "Road and court paint",
        [[(x, y, 0.18) for x, y in path] for _, width, path in D["paint"] if w == width],
        w / 2,
        "Stripe",
        land,
    )
windows = Mesh()
bands = Mesh()
rims = Mesh()
ribs = Mesh()
for b in D["buildings"]:
    h = b["h"]
    m = Mesh()
    for t in b["tri"]:
        m.flat(t, h)
        m.flat(t[::-1], 0)
    stadium = b["id"] == "r9249893"
    for ring in b["rings"]:
        for a, c in edges(ring):
            wall(m, a, c, 0, h)
            if h < 5:
                continue
            length = math.dist(a, c)
            wall(rims, a, c, h - 0.8, h, 0.09)

            def p(frac, a=a, c=c):
                return [u + (v - u) * frac for u, v in zip(a, c)]

            if stadium:
                for j in range(3):
                    wall(bands, a, c, 6 + j * 15, 10 + j * 15, 0.12)
                for j in range(max(1, round(length / 3))):
                    t = j / max(1, round(length / 3))
                    wall(ribs, p(t), p(min(1, t + 0.6 / length)), 0, h, 0.22)
            elif length > 2:
                n = max(1, round(h / 3.2))
                for j in range(n):
                    if not j and n > 6:
                        continue
                    z = h * j / n
                    pad = min(0.6 / length, 0.19)
                    wall(windows, p(pad), p(1 - pad), z + 0.55 * h / n, z + 0.91 * h / n, 0.055)
                if h > 40:
                    for j in range(5, n, 5):
                        wall(bands, a, c, h * j / n - 0.38, h * j / n + 0.25, 0.075)
    title = b["id"] + " " + (b["label"] or b["kind"])
    ob = m.finish(title, "Facade" if h > 35 else "Podium", built)
    ob["rf"] = "building"
    ob["osm_id"] = b["id"]
    ob["height_m"] = h
    ob["height_source"] = b["source"]
    ob.data.materials.append(mat["Roof"] if b["id"] != "r9382758" else mat["Terra"])
    for f in ob.data.polygons:
        if f.normal.z > 0.9:
            f.material_index = 1
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    assert (
        all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0
    ), title
    bm.free()
windows.finish("Ribbon glazing", "Glass", decor)
bands.finish("Spandrels", "Steel", decor)
rims.finish("Parapets", "Roofline", decor)
ribs.finish("Stadium fins", "Roofline", decor)
# Stadium roof seams link outer vertices to the closest point on the inner opening.
b = next(b for b in D["buildings"] if b["id"] == "r9249893")
a, c = b["rings"]
center = Vector((-173, 54))
seams = []
for p in a:
    ray = Vector(p) - center
    best = min(c, key=lambda q: abs((Vector(q) - center).angle(ray)))
    seams.append([(p[0], p[1], 55.1), (best[0], best[1], 55.1)])
lines("Roof seams", seams, 0.36, "Band", decor)
rng = random.Random(12)
for ix, key in enumerate(["Shade", "Green", "Leaf"]):
    bm = bmesh.new()
    for x, y, r in D["trees"][ix::3]:
        verts = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)["verts"]
        for v in verts:
            v.co.z *= 1.24
            v.co += Vector((x, y, 1.4 + 1.15 * r))
    mesh = bpy.data.meshes.new(key)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat[key])
    obj(key, mesh, park)
lines("Trunks", [[(x, y, 0), (x, y, r + 1.5)] for x, y, r in D["trees"]], 0.32, "Trunk", park)


def camera(name, pos, target, width):
    cam = obj(name, bpy.data.cameras.new(name), rig)
    cam.location = pos
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = width
    cam.data.clip_end = 5000
    return cam


s.camera = camera("Overview", (-185, -1280, 1310), (0, 0, 22), 1190)
camera("Junction", (0, -600, 700), (125, 40, 18), 700)
camera("Plan", (0, 0, 1600), (0, 0, 0), 1160)


def disc(name, p, r, key):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=r, radius2=r, depth=0.6)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat[key])
    o = obj(name, mesh, sites)
    o.location = p
    o.rotation_euler = s.camera.rotation_euler


axis = s.camera.rotation_euler.to_matrix() @ Vector((0, 0, 1))
for j, pos in enumerate(D["sites"], 1):
    x, y, h = pos
    top = Vector((x, y, 119 if j in (2, 9) else h + 22))
    o = obj("TX%02d" % j, None, sites)
    o.location = pos
    o.empty_display_type = "SPHERE"
    o.empty_display_size = 2
    o["site_id"] = j
    lines("Support %02d" % j, [[(x, y, 0.1), pos]], 1.2, "Pin", sites)
    lines("Callout %02d" % j, [[pos, top]], 0.72, "Signal", sites)
    disc("Antenna", pos, 3.4, "Signal")
    disc("Rim", top, 11, "Roofline")
    disc("Label", top + axis, 9.6, "Pin")
    text = bpy.data.curves.new("Number", "FONT")
    text.body = str(j)
    text.align_x = "CENTER"
    text.align_y = "CENTER"
    text.size = 17
    text.materials.append(mat["Core"])
    ob = obj("Station " + str(j), text, sites)
    ob.location = top + axis * 1.6
    ob.rotation_euler = s.camera.rotation_euler
for j, route in enumerate(D["routes"], 1):
    o = lines(
        "Route %d | LBS" % j, [[(x, y, 0.48 + j * 0.02) for t, x, y in route]], 1.95, "Route", mob
    )
    o["route_id"] = j
# Camera and viewport match the saved model; site callouts and routes can be toggled.
sun = obj("Afternoon", bpy.data.lights.new("Sun", "SUN"), rig)
sun.rotation_euler = (0.58, -0.46, -0.4)
sun.data.energy = 3.1
sun.data.angle = 0.13
s.world = bpy.data.worlds.new("Skylight")
s.world.use_nodes = True
background = s.world.node_tree.nodes.get("Background")
background.inputs[0].default_value = (0.74, 0.86, 1, 1)
background.inputs[1].default_value = 0.78
s.render.engine = "CYCLES"
s.cycles.samples = 10
s.cycles.use_denoising = True
s.cycles.max_bounces = 3
s.render.resolution_x = 2160
s.render.resolution_y = 1620
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
s.render.filepath = "//../previews/baoan.png"
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            v = area.spaces.active
            v.clip_end = 5500
            v.clip_start = 0.2
            v.region_3d.view_distance = 850
            v.region_3d.view_rotation = s.camera.rotation_euler.to_quaternion()
            v.region_3d.view_perspective = "CAMERA"
            v.overlay.show_overlays = False
            v.shading.color_type = "MATERIAL"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(R / "blender/baoan.blend"), compress=True)
print("Blender OK:", len(built.objects), "closed buildings")
