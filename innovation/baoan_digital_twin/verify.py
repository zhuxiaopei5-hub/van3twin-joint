"""Offline checks, with no Blender or Sionna runtime required."""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    m = load("results/map_check.json")
    l = load("inputs/lbs.json")
    export = load("results/export.json")
    config = load("results/rt_check.json")
    for name, h in m["map_sha256"].items():
        rel = "inputs/" if name == "lbs.json" else "../../LBS_reproduction/lbs_handover/data/"
        assert digest(rel + name) == h, name
    for name, h in config["input_sha256"].items():
        assert digest(name) == h, name
    assert (
        digest("blender/baoan.blend")
        == export["blend_sha256"]
        == load("inputs/prisms.json")["blend_sha256"]
    )
    assert digest("rt/scene.xml") == export["scene_sha256"]
    for mesh, s in export["meshes"].items():
        assert digest("rt/" + mesh + ".ply") == s["sha256"]
    assert export["building_count"] == m["included"] == 42
    assert min(m["route_clearance_m"] + m["site_clearance_m"]) > 0
    assert digest("results/channels.csv") == config["channels_sha256"]
    assert len(l["routes"]) == 6 and len(l["sites"]) == 9
    pos = {
        (i, t): (x, y, l["ueHeight"]) for i, route in enumerate(l["routes"], 1) for t, x, y in route
    }
    freqs = {5290000000, 5890000000, 35000000000}
    assert set(config["frequencies_hz"]) == freqs
    assert not config["los_mismatches"]
    assert config["los_checks"] == len(set(pos.values())) * len(freqs) * 9
    seen = set()
    counts = Counter()
    visible = Counter()
    example = {}
    with (HERE / "results/channels.csv").open() as stream:
        for r in csv.DictReader(stream):
            i, t, f, j = int(r["route"]), float(r["time_s"]), int(r["frequency_hz"]), int(r["site"])
            key = (i, t, f, j)
            assert key not in seen and 1 <= j <= 9 and f in freqs
            seen.add(key)
            p = tuple(float(r[a]) for a in ["x_m", "y_m", "z_m"])
            assert p == pos[i, t] and math.isclose(
                math.dist(p, l["sites"][j - 1]), float(r["distance_m"])
            )
            los, n = int(r["los"]), int(r["paths"])
            assert los in (0, 1) and n >= los
            if n:
                assert math.isfinite(float(r["incoherent_gain_db"]))
                extra = float(r["first_delay_s"]) * 299792458 - float(r["distance_m"])
                assert extra >= -0.01 and (not los or abs(extra) < 0.01)
            else:
                assert r["first_delay_s"] == r["incoherent_gain_db"] == ""
            counts[f, "LOS" if los else "NLOS_multipath" if n else "unresolved"] += 1
            visible[i, t, f] += los
            if i == 6 and t == 38 and f == 35000000000 and j in (6, 9):
                example[j] = r
    assert len(seen) == len(pos) * len(freqs) * 9 == config["total_rows"]
    assert min(visible.values()) > 0
    for (f, k), count in counts.items():
        assert config["counts"][str(f)][k] == count
    rays = load("results/rays_r6.json")
    for j in [6, 9]:
        paths = [a for a in rays if a["site"] == j]
        assert len(paths) == int(example[j]["paths"])
        assert math.isclose(
            10 * math.log10(sum(a["power"] for a in paths)), float(example[j]["incoherent_gain_db"])
        )
        assert any(p["interactions"] == 0 for p in paths) == bool(int(example[j]["los"]))
    print(
        "PASS | 42 buildings | 6 routes | 9 sites | 3 bands |",
        len(seen),
        "rows | min visible sites",
        min(visible.values()),
    )


if __name__ == "__main__":
    main()
