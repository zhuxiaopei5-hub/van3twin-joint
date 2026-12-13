"""Resolve intersecting podiums into an external shell, preserving stadium openings."""

import hashlib
import json
import struct
from xml.etree import ElementTree as ET

import shapely as sh
from geometry import ROOT, Polygon, clean, facets, pieces, rings

out = ROOT / "rt"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_parts():
    packet = json.loads((ROOT / "inputs/prisms.json").read_text())
    assert packet["blend_sha256"] == sha(ROOT / "blender/baoan.blend")
    for obj in packet["parts"]:
        p = clean(sh.union_all([Polygon(t) for t in obj["top"]]))
        assert p.is_valid and p.area > 0
        if obj["osm_id"] == "r9249893":
            assert len(p.interiors) == 1
        yield obj["z"], p, obj["name"]


def ply(name, triangles):
    idx = {}
    fs = []
    for t in triangles:
        face = [idx.setdefault(tuple(pt), len(idx)) for pt in t]
        assert len(set(face)) == 3
        fs.append(face)
    assert len({tuple(sorted(f)) for f in fs}) == len(fs)
    path = out / (name + ".ply")
    with path.open("wb") as w:
        header = (
            "ply\nformat binary_little_endian 1.0\ncomment Baoan - OpenStreetMap contributors, ODbL\n"
            f"element vertex {len(idx)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(fs)}\nproperty list uchar int vertex_indices\nend_header\n"
        )
        w.write(header.encode())
        for v in idx:
            w.write(struct.pack("<3f", *v))
        for f in fs:
            w.write(struct.pack("<B3i", 3, *f))
    return {"vertices": len(idx), "triangles": len(fs), "sha256": sha(path)}


def flat(g, z):
    return [[(x, y, z) for x, y in t] for poly in pieces(g) for t in facets(poly)]


def main():
    ground, *buildings = sorted(read_parts(), key=lambda o: o[0])
    levels = sorted(set(h for h, p, n in buildings))
    slabs = [clean(sh.union_all([p for z, p, n in buildings if z >= h])) for h in levels] + [
        Polygon()
    ]
    m = json.loads((ROOT / "results/map_check.json").read_text())
    assert abs(m["footprints_union_m2"] - slabs[0].area) < 0.01
    faces = []
    bottom = 0
    for z, g, above in zip(levels, slabs, slabs[1:]):
        faces.extend(flat(g.difference(above), z))
        for poly in pieces(g):
            for ring in rings(poly):
                for a, b in zip(ring, ring[1:] + ring[:1]):
                    faces.extend(
                        [
                            [(a[0], a[1], bottom), (*b, bottom), (*b, z)],
                            [(*a, bottom), (*b, z), (*a, z)],
                        ]
                    )
        bottom = z
    meshes = {
        "buildings": ply("buildings", faces),
        "ground": ply("ground", flat(ground[1].difference(slabs[0]), 0)),
    }
    scene = ET.Element("scene", version="2.1.0")
    for name, material in [("buildings", "concrete"), ("ground", "asphalt_concrete")]:
        bsdf = ET.SubElement(scene, "bsdf", type="itu-radio-material", id="mat-" + material)
        ET.SubElement(bsdf, "string", name="type", value=material)
        ET.SubElement(bsdf, "float", name="thickness", value="0.2")
        shape = ET.SubElement(scene, "shape", type="ply", id="mesh-" + name)
        ET.SubElement(shape, "string", name="filename", value=name + ".ply")
        ET.SubElement(shape, "boolean", name="face_normals", value="true")
        ET.SubElement(shape, "ref", id="mat-" + material, name="bsdf")
    ET.indent(scene)
    ET.ElementTree(scene).write(out / "scene.xml", encoding="utf-8", xml_declaration=True)
    info = dict(
        meshes=meshes,
        blend_sha256=sha(ROOT / "blender/baoan.blend"),
        scene_sha256=sha(out / "scene.xml"),
        height_bands_m=levels,
        building_count=len(buildings),
    )
    (ROOT / "results/export.json").write_text(json.dumps(info, indent=2) + "\n")
    print(info)


if __name__ == "__main__":
    main()
