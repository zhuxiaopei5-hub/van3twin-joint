from pathlib import Path

import bpy

out = Path(__file__).resolve().parents[1] / "previews"
s = bpy.context.scene
for cam, name in [("Overview", "baoan"), ("Plan", "plan")]:
    s.camera = bpy.data.objects[cam]
    if cam == "Plan":
        s.render.resolution_x = 1800
        s.render.resolution_y = 1660
        s.camera.data.ortho_scale = 990
        for ob in bpy.data.collections["05 | LBS stations - visual only"].objects:
            if ob.type in ("MESH", "FONT"):
                ob.rotation_euler = s.camera.rotation_euler
    s.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)
