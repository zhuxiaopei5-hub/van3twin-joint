"""Run inside Blender after reopening the saved .blend. Extract RF prisms only."""

import hashlib
import json
from pathlib import Path

import bmesh
import bpy

root = Path(__file__).resolve().parents[1]
parts = []
for item in bpy.context.scene.objects:
    if not item.get("rf"):
        continue
    mesh = bmesh.new()
    mesh.from_mesh(item.data)
    mesh.transform(item.matrix_world)
    mesh.normal_update()
    if item["rf"] == "building":
        assert all(e.is_manifold and e.is_contiguous for e in mesh.edges)
        assert all(abs(f.normal.z) < 1e-5 or abs(f.normal.z) > 0.99999 for f in mesh.faces)
        assert mesh.calc_volume(signed=True) > 0
    top = round(max(v.co.z for v in mesh.verts), 3)
    assert all(round(v.co.z, 3) in (0, top) for v in mesh.verts)
    faces = [
        [[round(v.co.x, 3), round(v.co.y, 3)] for v in f.verts]
        for f in mesh.faces
        if f.normal.z > 0.99
    ]
    parts.append(dict(name=item.name, osm_id=item.get("osm_id"), z=top, top=faces))
    mesh.free()
parts.sort(key=lambda p: p["name"])
assert len(parts) == 43 and sum(o["z"] == 0 for o in parts) == 1
sha = hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()
(root / "inputs/prisms.json").write_text(json.dumps(dict(blend_sha256=sha, parts=parts)))
print("Reopened Blender model: exported", len(parts), "physical objects")
