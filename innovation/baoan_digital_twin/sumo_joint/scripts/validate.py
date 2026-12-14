"""Independent checks on the actual SUMO output, before any channel or packet run."""

import json
import math
import subprocess
from xml.etree import ElementTree as et

import mobility as m
import numpy as np
import shapely as sh
from export_rt import ROOT, read_parts, sha

GATE = m.OUT / "validation.json"


def track(i):
    return np.genfromtxt(
        m.TR / f"R{i}.csv", names=True, delimiter=",", dtype=None, encoding="utf8"
    ).view(np.recarray)


def hashes():
    files = [
        *m.NET.glob("*.xml"),
        *m.NET.glob("*.sumocfg"),
        *m.TR.glob("R*.csv"),
        *ROOT.glob("rt/*.ply"),
        ROOT / "rt/scene.xml",
        ROOT / "inputs/lbs.json",
        ROOT / "inputs/prisms.json",
    ]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(files)}


def gate():
    if not __debug__:
        raise RuntimeError("Run Python without -O")
    report = json.loads(GATE.read_text())
    assert report["passed"] == 6 and report["sha256"] == hashes(), "Repeat mobility validation"
    return report["routes"]


def road_check(q):
    # Test every straight front-axial trace against its named OSM road.
    # Turning connectors and the explicit stadium spur are simulated geometry.
    names = {"xinhu": "新湖路", "yuan": "裕安一路", "chuanghui": "创辉路", "jinlan": "金兰路"}
    for edge in dict.fromkeys(q.edge):
        if edge.startswith(("right", "left", "stadium_spur")):
            continue
        name = names[edge.split("_")[0]]
        rows = q[q.edge == edge]
        points = sh.points(rows.front_x, rows.front_y)
        roads = [
            (sh.LineString(xy), t)
            for xy, t in m.ways.values()
            if t.get("name") == name and t.get("highway")
        ]
        midpoint = points[len(points) // 2]
        closest, tags = min(roads, key=lambda pair: pair[0].distance(midpoint))
        if tags.get("oneway") == "yes":
            assert closest.project(points[-1]) > closest.project(points[0]), edge
        deviation = max(sh.distance(points, sh.union_all([line for line, _ in roads])))
        assert deviation < 4, edge
        print(edge, name, round(deviation, 3), "m")


def check(i, expected, buildings):
    trips = et.parse(m.RAW / f"R{i}.trip.xml").findall("tripinfo")
    assert len(trips) == 1 and not trips[0].get("vaporized") and int(trips[0].get("rerouteNo")) == 0
    assert not (m.RAW / f"R{i}.log").read_text().strip()
    q = track(i)
    road_check(q)
    dt = m.DT
    assert (
        list(dict.fromkeys(q.edge))
        == et.parse(m.NET / f"R{i}.rou.xml").find("route").get("edges").split()
    )
    assert (
        trips[0].get("arrivalLane") == q.edge[-1] + "_0"
        and float(trips[0].get("arrival")) > q.t[-1]
    )
    assert (
        q.t[0] == 0
        and np.allclose(np.diff(q.t), dt)
        and q.speed[0] == 0
        and q.speed[-1] < 0.01
        and min(q.speed[1:-1]) > 0.01
    )
    assert max(q.speed) <= m.V + 0.01 and -2.21 <= min(q.accel) < -1 and 1 < max(q.accel) <= 1.71
    assert max(abs(np.diff(q.speed) / dt - q.accel[1:])) < 0.00001
    ds = np.hypot(np.diff(q.front_x), np.diff(q.front_y))
    assert max(abs(ds - q.speed[1:] * dt)) < 0.001
    h = np.unwrap(np.radians(q.angle))
    assert np.allclose(q.x + m.L / 2 * np.sin(h), q.front_x, atol=1e-6) and np.allclose(
        q.y + m.L / 2 * np.cos(h), q.front_y, atol=1e-6
    )
    lat = max(abs(np.diff(h) * q.speed[1:] / dt))
    assert lat < 2.5 and max(abs(np.diff(h))) < np.radians(3)
    bends = []
    turning = np.flatnonzero(abs(np.diff(h)) > 1e-6)
    if len(turning):
        for group in np.split(turning, np.flatnonzero(np.diff(turning) > 1) + 1):
            a, b = group[0], group[-1] + 1
            change = np.degrees(h[b] - h[a])
            assert 85 < abs(change) < 95 and max(q.speed[a : b + 1]) < 4.71
            assert max(q.speed[max(0, a - 120) : a]) > 6 and max(q.speed[b : b + 120]) > 6
            bends.append(
                {
                    "direction": "R" if change > 0 else "L",
                    "start": q.t[a],
                    "end": q.t[b],
                    "degrees": round(change, 3),
                    "peak_speed": round(max(q.speed[a : b + 1]), 3),
                }
            )
    assert "".join(b["direction"] for b in bends) == expected
    clearance = sh.LineString(np.c_[q.x, q.y]).distance(buildings) - math.hypot(m.L, m.W) / 2
    err = np.linalg.norm(np.array([q.x[-1], q.y[-1]]) - m.lbs["waypoints"][i - 1][-1])
    assert clearance > 0 and err < (22 if i == 3 else 6)
    if i == 3:
        road = sh.LineString(m.ways["972623139"][0])
        assert road.project(sh.Point(q.x[-1], q.y[-1])) > road.project(
            sh.Point(q.x[-100], q.y[-100])
        )
    row = {
        "route": i,
        "seconds": q.t[-1],
        "frames": len(q),
        "front_distance_m": sum(ds),
        "vmax": max(q.speed),
        "amin": min(q.accel),
        "amax": max(q.accel),
        "lateral_peak": lat,
        "clearance_lower_m": clearance,
        "endpoint_error_m": err,
        "simulated_spur": i == 4,
        "turns": bends,
    }
    return {k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    buildings = sh.union_all([p for z, p, n in read_parts() if z > 0])
    rows = []
    for i, expected in enumerate(("R", "", "L", "RL", "R", "RR"), 1):
        row = check(i, expected, buildings)
        print(row)
        rows.append(row)
    GATE.write_text(
        json.dumps(
            {
                "passed": len(rows),
                "sumo": subprocess.check_output(["sumo", "--version"], text=True).splitlines()[0],
                "routes": rows,
                "sha256": hashes(),
            },
            indent=2,
        )
        + "\n"
    )
