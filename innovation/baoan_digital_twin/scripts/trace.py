"""Static Sionna RT channel samples for LBS trajectories, independent of the controller."""

import csv
import json
import math
from collections import Counter, defaultdict

import drjit as dr
import mitsuba as mi
import numpy as np
from export_rt import ROOT, read_parts, sha
from shapely import LineString, Point, STRtree
from sionna import rt

dr.set_thread_count(5)
C = 299792458.0
FREQ = [5.29e9, 5.89e9, 35e9]
BATCH = 32
PARAMS = dict(
    max_depth=3,
    los=True,
    specular_reflection=True,
    refraction=False,
    diffuse_reflection=False,
    diffraction=False,
    synthetic_array=True,
    samples_per_src=10000,
    max_num_paths_per_src=100000,
    seed=42,
)


def main():
    lbs = json.loads((ROOT / "inputs/lbs.json").read_text())
    sites = np.array(lbs["sites"])
    points = defaultdict(list)
    for r, route in enumerate(lbs["routes"], 1):
        for t, x, y in route:
            points[x, y, lbs["ueHeight"]].append((r, t))
    coords = list(points)
    scene = rt.load_scene(str(ROOT / "rt/scene.xml"), merge_shapes=False)
    assert set(scene.objects) == {"buildings", "ground"}
    for what in ["tx_array", "rx_array"]:
        setattr(
            scene, what, rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
        )
    for i, p in enumerate(sites, 1):
        scene.add(rt.Transmitter("tx%d" % i, position=p.tolist()))
    solver = rt.PathSolver()
    # The 2D footprint of a prism only blocks a ray below its roof.
    parts = [(z, p) for z, p, n in read_parts() if z > 0]
    index = STRtree([p for z, p in parts])

    def visible(site, rx):
        line = LineString([site[:2], rx[:2]])
        for i in index.query(line, predicate="intersects"):
            z, p = parts[i]
            # RX is lower than every building; test the lowest crossing.
            low = (
                rx[2]
                + (site[2] - rx[2]) * p.intersection(line).distance(Point(rx[:2])) / line.length
            )
            if low < z:
                return False
        return True

    checks = np.array([[visible(tx, p) for tx in sites] for p in coords])
    config = dict(
        sionna_rt=rt.__version__,
        mitsuba=mi.__version__,
        variant=mi.variant(),
        parameters=PARAMS,
        batch=BATCH,
        frequencies_hz=FREQ,
        sites=len(sites),
        rx_unique=len(coords),
        antenna="1x1 iso V",
        input_sha256={
            k: sha(ROOT / k)
            for k in ["rt/scene.xml", "rt/buildings.ply", "rt/ground.ply", "inputs/lbs.json"]
        },
    )
    counts = {}
    allrows = []
    mismatches = []
    example = []
    for f in FREQ:
        scene.frequency = f
        cnt = Counter()
        max_error = 0
        for k in range(0, len(coords), BATCH):
            batch = coords[k : k + BATCH]
            for j, p in enumerate(batch):
                scene.add(rt.Receiver("rx%d" % j, position=list(p)))
            paths = solver(scene, **PARAMS)
            valid = paths.valid.numpy().astype(bool)
            a, b = paths.a
            power = (
                a.numpy()[:, 0, :, 0, :].astype(float) ** 2
                + b.numpy()[:, 0, :, 0, :].astype(float) ** 2
            )
            tau = paths.tau.numpy().astype(float)
            direct = (paths.interactions.numpy() == 0).all(axis=0) & valid
            assert np.isfinite(power[valid]).all() and np.isfinite(tau[valid]).all()
            for j, p in enumerate(batch):
                scene.remove("rx%d" % j)
                for i, tx in enumerate(sites):
                    d = float(np.linalg.norm(tx - p))
                    mask = valid[j, i] & (power[j, i] > 0)
                    n = int(mask.sum())
                    los = bool(direct[j, i].any())
                    if f == 35e9 and (6, 38) in points[p] and i + 1 in (6, 9):
                        vertices = paths.vertices.numpy()[:, j, i, :, :]
                        interactions = paths.interactions.numpy()[:, j, i, :]
                        for q in np.flatnonzero(mask):
                            hits = vertices[interactions[:, q] != 0, q, :].tolist()
                            polyline = [tx.tolist(), *hits, list(p)]
                            assert (
                                abs(
                                    sum(math.dist(a, b) for a, b in zip(polyline, polyline[1:]))
                                    - tau[j, i, q] * C
                                )
                                < 0.01
                            )
                            example.append(
                                dict(
                                    site=i + 1,
                                    points=polyline,
                                    interactions=len(hits),
                                    power=float(power[j, i, q]),
                                )
                            )
                    if los != checks[k + j, i]:
                        mismatches.append([f, p, i + 1, los])
                    if n:
                        delay = float(tau[j, i][mask].min())
                        assert delay * C >= d - 0.01
                        if los:
                            err = abs(delay * C - d)
                            max_error = max(max_error, err)
                            assert err < 0.01
                        gain = 10 * math.log10(float(power[j, i][mask].sum()))
                    else:
                        delay = gain = None
                    assert n or not los
                    for route, t in points[p]:
                        allrows.append([route, t, int(f), i + 1, *p, d, int(los), n, gain, delay])
                        cnt["LOS" if los else "NLOS_multipath" if n else "unresolved"] += 1
            if k % (BATCH * 5) == 0:
                print(f, k, len(coords), cnt, flush=True)
        counts[str(int(f))] = {**cnt, "max_los_range_error_m": max_error}
    config.update(
        counts=counts,
        los_checks=len(coords) * len(sites) * len(FREQ),
        los_mismatches=mismatches,
        total_rows=len(allrows),
    )
    output = ROOT / "results/channels.csv"
    with output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "route",
                "time_s",
                "frequency_hz",
                "site",
                "x_m",
                "y_m",
                "z_m",
                "distance_m",
                "los",
                "paths",
                "incoherent_gain_db",
                "first_delay_s",
            ]
        )
        writer.writerows(sorted(allrows))
    (ROOT / "results/rays_r6.json").write_text(json.dumps(example, indent=2) + "\n")
    config["channels_sha256"] = sha(output)
    (ROOT / "results/rt_check.json").write_text(json.dumps(config, indent=2) + "\n")
    print(counts, "LOS mismatches", len(mismatches))
    assert not mismatches


if __name__ == "__main__":
    main()
