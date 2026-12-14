"""From accepted SUMO tracks to the VaN3Twin replay interface."""

import csv
import json
import math

import mobility as m
import numpy as np
from validate import ROOT, gate, sha, track

SITES = {1: 3, 2: 1, 3: 2, 4: 4, 5: 6, 6: 9}
POS = {k: tuple(m.lbs["sites"][v - 1]) for k, v in SITES.items()}
RADIO = [(5290000000, 80000000), (5890000000, 10000000)]
INPUT = m.RAW / "inputs"
META = m.OUT / "channels.json"


def antenna(row, radio):
    h = math.radians(row.angle)
    d = 0.7 if radio == 0 else -0.7
    return (float(row.x + d * math.sin(h)), float(row.y + d * math.cos(h)), 1.8)


def solve(radio, tx, receivers):
    from trace import BATCH, PARAMS, C, rt

    f, bw = RADIO[radio]
    grid = f + np.linspace(-bw / 2, bw / 2, 65)
    scene = rt.load_scene(str(ROOT / "rt/scene.xml"), merge_shapes=False)
    scene.frequency = f
    for name in ("rx_array", "tx_array"):
        setattr(
            scene, name, rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
        )
    for i in tx:
        scene.add(rt.Transmitter(f"tx{i}", position=list(POS[i])))
    solver = rt.PathSolver()
    out = {}
    for k in range(0, len(receivers), BATCH):
        batch = receivers[k : k + BATCH]
        for j, p in enumerate(batch):
            scene.add(rt.Receiver(f"rx{j}", position=list(p)))
        paths = solver(scene, **PARAMS)
        valid = paths.valid.numpy().astype(bool)
        a, b = paths.a
        coef = a.numpy()[:, 0, :, 0, :].astype(float) + 1j * b.numpy()[:, 0, :, 0, :].astype(float)
        tau = paths.tau.numpy().astype(float)
        direct = (paths.interactions.numpy() == 0).all(axis=0) & valid
        assert np.isfinite(coef[valid]).all() and np.isfinite(tau[valid]).all()
        for j, p in enumerate(batch):
            for l, i in enumerate(tx):
                dist = math.dist(POS[i], p)
                mask = valid[j, l] & (abs(coef[j, l]) > 0)
                delay = tau[j, l, mask]
                c = coef[j, l, mask]
                los = int(direct[j, l, mask].any())
                gain = inc = -300.0
                first = dist / C
                if len(c):
                    first = float(min(delay))
                    assert first * C >= dist - 0.02 and (not los or abs(first * C - dist) < 0.02)
                    phase = np.exp(-2j * np.pi * grid[:, None] * delay[None, :])
                    gain = 10 * math.log10(max(1e-30, float(np.mean(abs(phase @ c) ** 2))))
                    inc = 10 * math.log10(float(sum(abs(c) ** 2)))
                assert -300 <= gain < 0 and first > 0
                out[i, p] = [f, bw, gain, first, len(c), los, "static", dist, inc]
            scene.remove(f"rx{j}")
        if k % 512 == 0:
            print("radio", radio, k, len(receivers), flush=True)
    return out


def signature(d):
    return {k: sha(d / k) for k in ("channels.csv", "mobility.csv")}


def ready():
    rows = gate()
    meta = json.loads(META.read_text())
    assert meta["validation"] == sha(m.OUT / "validation.json")
    for r in rows:
        i = r["route"]
        assert signature(INPUT / f"R{i}") == meta["routes"][str(i)]["sha256"]
    return rows


def main():
    rows = gate()
    from trace import BATCH, PARAMS, rt

    qs = {r["route"]: track(r["route"]) for r in rows}
    aps = list(range(2, 7))
    fixed = {}
    for i in aps[:-1]:
        links = solve(0, [i], [POS[j] for j in aps if i < j])
        for j in aps:
            if i < j:
                fixed[i, j] = links[i, POS[j]]
    dynamic = []
    for band, ids in enumerate((aps, [1])):
        points = list(dict.fromkeys(antenna(r, band) for q in qs.values() for r in q))
        dynamic.append(solve(band, ids, points))
    meta = {
        "validation": sha(m.OUT / "validation.json"),
        "sionna": rt.__version__,
        "sites": SITES,
        "radio": RADIO,
        "parameters": PARAMS,
        "batch": BATCH,
        "routes": {},
    }
    for i, q in qs.items():
        d = INPUT / f"R{i}"
        d.mkdir(parents=True, exist_ok=True)
        stats = {a: {"los": 0, "no_path": 0} for a in POS}
        with (d / "mobility.csv").open("w") as f, (d / "channels.csv").open("w") as g:
            mob = csv.writer(f, lineterminator="\n")
            ch = csv.writer(g, lineterminator="\n")
            mob.writerow(
                ["time_s", "node", "name", "active", "x", "y", "z", "speed_mps", "angle_deg"]
            )
            ch.writerow(
                [
                    "time_s",
                    "radio",
                    "tx",
                    "rx",
                    "frequency_hz",
                    "bandwidth_hz",
                    "gain_db",
                    "delay_s",
                    "paths",
                    "los",
                    "blockers",
                    "distance_m",
                    "incoherent_gain_db",
                ]
            )
            for k in range(len(q) + 10):
                r = q[min(k, len(q) - 1)]
                t = k / 10
                mob.writerow(
                    [t, 0, "veh1", 1, r.x, r.y, 1.8, r.speed if k < len(q) else 0, r.angle]
                )
                for a, p in POS.items():
                    mob.writerow([t, a, "rsu" if a == 1 else f"wifi{a - 1}", 1, *p, 0, 0])
                for (a, b), vals in fixed.items():
                    for x, y in [(a, b), (b, a)]:
                        ch.writerow([t, 0, x, y, *vals])
                for a in POS:
                    band = int(a == 1)
                    vals = dynamic[band][a, antenna(r, band)]
                    for x, y in [(a, 0), (0, a)]:
                        ch.writerow([t, band, x, y, *vals])
                    if k < len(q):
                        stats[a]["los"] += vals[5]
                        stats[a]["no_path"] += int(vals[4] == 0)
        meta["routes"][i] = {"samples": len(q), "links": stats, "sha256": signature(d)}
        print(i, stats)
    META.write_text(json.dumps(meta, indent=2) + "\n")
    ready()


if __name__ == "__main__":
    main()
