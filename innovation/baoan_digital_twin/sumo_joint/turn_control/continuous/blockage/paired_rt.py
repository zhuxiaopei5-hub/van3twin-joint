"""Compare 5.29 GHz snapshots using identical ego poses with and without a moving prism."""

import csv
from trace import PARAMS, C, dr, rt
from xml.etree import ElementTree as ET

import numpy as np
from channels import POS, RADIO
from shadow import intersects, pose
from summary import save
from traffic import HEIGHT, HERE, LENGTH, ROOT, WIDTH, WORK


def scene_path():
    WORK.mkdir(exist_ok=True, parents=True)
    source = ROOT.parent / "rt"
    tree = ET.parse(source / "scene.xml")
    for filename in tree.iterfind('.//string[@name="filename"]'):
        filename.set("value", str(source / filename.get("value")))
    mesh = WORK / "truck.ply"
    with mesh.open("w") as f:
        f.write(
            "ply\nformat ascii 1.0\nelement vertex 8\nproperty float x\nproperty float y\nproperty float z\nelement face 12\nproperty list uchar int vertex_indices\nend_header\n"
        )
        for z in [-HEIGHT / 2, HEIGHT / 2]:
            for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                print(x * LENGTH / 2, y * WIDTH / 2, z, file=f)
        for a, b, c, d in [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]:
            print(3, a, b, c, file=f)
            print(3, a, c, d, file=f)
    mat = ET.SubElement(tree.getroot(), "bsdf", type="itu-radio-material", id="mat-metal")
    ET.SubElement(mat, "string", name="type", value="metal")
    ET.SubElement(mat, "float", name="thickness", value="0.02")
    obj = ET.SubElement(tree.getroot(), "shape", type="ply", id="mesh-truck")
    ET.SubElement(obj, "string", name="filename", value=str(mesh))
    ET.SubElement(obj, "boolean", name="face_normals", value="true")
    ET.SubElement(obj, "ref", id="mat-metal", name="bsdf")
    tree.write(WORK / "moving.xml")
    return WORK / "moving.xml"


def solve(rows, with_truck):
    scene = rt.load_scene(
        str(scene_path() if with_truck else ROOT.parent / "rt/scene.xml"), merge_shapes=False
    )
    f, bw = RADIO[0]
    scene.frequency = f
    for name in ("rx_array", "tx_array"):
        setattr(
            scene, name, rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
        )
    for i in range(2, 7):
        scene.add(rt.Transmitter(f"tx{i}", position=list(POS[i])))
    scene.add(rt.Receiver("ego", position=list(pose(rows[0], "ego"))))
    grid = f + np.linspace(-bw / 2, bw / 2, 65)
    solver = rt.PathSolver()
    out = {}
    for j, row in enumerate(rows):
        scene.get("ego").position = list(pose(row, "ego"))
        if with_truck:
            truck = scene.objects["truck"]
            truck.position = list(pose(row, "lead"))
            truck.orientation = [float(row["lead_yaw"]), 0, 0]
            assert np.allclose(
                truck.position.numpy().ravel(), pose(row, "lead"), atol=0.002, rtol=0
            )
        paths = solver(scene, **PARAMS)
        valid = paths.valid.numpy().astype(bool)
        a, b = paths.a
        coeff = a.numpy()[0, 0, :, 0, :].astype(float) + 1j * b.numpy()[0, 0, :, 0, :].astype(float)
        tau = paths.tau.numpy()[0].astype(float)
        direct = (paths.interactions.numpy() == 0).all(axis=0)[0]
        for k, site in enumerate(range(2, 7)):
            mask = valid[0, k] & (abs(coeff[k]) > 0)
            los = int(direct[k, mask].any())
            gain = ""
            if mask.any():
                cfr = np.exp(-2j * np.pi * grid[:, None] * tau[k, mask][None, :]) @ coeff[k, mask]
                gain = round(float(10 * np.log10(np.mean(abs(cfr) ** 2))), 6)
                assert -300 < gain < 0
                if los:
                    assert (
                        abs(
                            C * tau[k, mask].min()
                            - np.linalg.norm(np.array(POS[site]) - pose(row, "ego"))
                        )
                        < 0.03
                    )
            out[j, site] = (los, gain, int(mask.sum()))
        if not j % 20:
            print("truck", with_truck, "snapshot", j, flush=True)
    return out


def main():
    dr.set_thread_count(2)
    with (HERE / "traffic.csv").open() as f:
        rows = list(csv.DictReader(f))[::5]
    static = solve(rows, False)
    dynamic = solve(rows, True)
    pairs = []
    for (j, i), (los, gain, n) in static.items():
        d, v, k = dynamic[j, i]
        row = rows[j]
        pairs.append(
            {
                "t": row["t"],
                "ap": i,
                "static_los": los,
                "dynamic_los": d,
                "blocked": int(los and not d),
                "geometry": int(intersects(row, POS[i], 0)),
                "forecast_1s": int(intersects(row, POS[i], 1)),
                "static_db": gain,
                "dynamic_db": v,
                "static_paths": n,
                "dynamic_paths": k,
            }
        )
    save(HERE / "channels.csv", pairs)
    print("R2", len(pairs), "blocked", sum(r["blocked"] for r in pairs))


if __name__ == "__main__":
    main()
