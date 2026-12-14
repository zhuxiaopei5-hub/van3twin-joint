"""Build a directed, single-lane SUMO corridor from LBS and OSM control points."""

import csv
import math
import subprocess
import xml.etree.ElementTree as et
from pathlib import Path

import numpy as np
from geometry import lbs, ways
from shapely import LineString, Point

ROOT = Path(__file__).resolve().parents[1]
NET = ROOT / "network"
RAW = ROOT / "local"
TR = ROOT / "trajectories"
OUT = ROOT / "results"
W = 1.85
L = 4.8
V = 13.89
TURN = 4.7
R = lbs["turnRadius"]
DT = 0.1


def unit(v):
    return v / np.linalg.norm(v)


def xy(a):
    return ",".join(f"{v:.7f}" for v in a)


def write(x, path):
    et.indent(x)
    et.ElementTree(x).write(path, encoding="UTF-8", xml_declaration=True)


def network():
    # Oriented car paths: the split points are tangent points, not extra traffic lights.
    s, i1, e1 = map(np.array, lbs["waypoints"][0])
    i2 = np.array(lbs["waypoints"][1][2])
    i3 = np.array(lbs["waypoints"][3][3])
    d = unit(i2 - i1)
    u = unit(i3 - i2)
    s = i1 + d * ((s - i1) @ d)

    def at_end(k, origin, direction):
        p = np.array(lbs["waypoints"][k - 1][-1])
        return origin + direction * ((p - origin) @ direction)

    e2 = at_end(2, i2, d)
    e5 = at_end(5, i3, u)
    southwest = LineString(ways["972623139"][0])
    assert ways["972623139"][1]["oneway"] == "yes"
    i2w = i2 + d * ((np.array(southwest.coords[0]) - i2) @ d)
    e3 = np.array(
        southwest.interpolate(southwest.project(Point(lbs["waypoints"][2][-1]))).coords[0]
    )
    e4 = np.array(lbs["waypoints"][3][-1])
    e6 = np.array(lbs["waypoints"][5][-1])

    # Identical in/out tangents, even at the two different splits of Yu'an Road.
    def bend(at, axis, end):
        v = unit(end - at)
        phi = math.atan2(axis[0] * v[1] - axis[1] * v[0], axis @ v)
        z = at - axis * R * math.tan(abs(phi) / 2)
        n = np.array([-axis[1], axis[0]]) * np.sign(phi)
        arc = [
            z + R * ((1 - math.cos(t)) * n + math.sin(t) * axis)
            for t in np.linspace(0, abs(phi), 121)
        ]
        return [z - 4 * axis, *arc, arc[-1] + 5 * v]

    A = bend(i1, d, e1)
    B = bend(i2, d, i3)
    C = bend(i2w, d, e3)
    F = bend(i3, u, e4)
    G = bend(i3, u, e6)
    # Branch left/right turns at a common point upstream of the tangent.
    fork = i3 - 22 * u
    segments = {
        "xinhu_s": [s, A[0]],
        "right1": A,
        "jinlan": [A[-1], e1],
        "xinhu_mid": [A[0], B[0]],
        "xinhu_cross": [B[0], C[0]],
        "xinhu_n": [C[0], e2],
        "left2": C,
        "yuan_sw": [C[-1], e3],
        "right2": B,
        "yuan_ne": [B[-1], fork],
        "left3": [fork, *F],
        "stadium_spur": [F[-1], e4],
        "yuan_exit": [fork, e5],
        "right3": [fork, *G],
        "chuanghui": [G[-1], e6],
    }
    routes = [
        "xinhu_s right1 jinlan",
        "xinhu_s xinhu_mid xinhu_cross xinhu_n",
        "xinhu_s xinhu_mid xinhu_cross left2 yuan_sw",
    ]
    routes += [
        "xinhu_s xinhu_mid right2 yuan_ne " + x
        for x in ("left3 stadium_spur", "yuan_exit", "right3 chuanghui")
    ]
    nd = et.Element("nodes")
    ed = et.Element("edges")
    ids = {}
    for name, points in segments.items():
        for p in [points[0], points[-1]]:
            if xy(p) not in ids:
                node = "n" + str(len(ids))
                ids[xy(p)] = node
                et.SubElement(
                    nd,
                    "node",
                    id=node,
                    x=xy(p).split(",")[0],
                    y=xy(p).split(",")[1],
                    type="unregulated",
                    radius="0",
                )
        limit = TURN if len(points) > 2 else (8.33 if name == "stadium_spur" else V)
        et.SubElement(
            ed,
            "edge",
            {
                "id": name,
                "from": ids[xy(points[0])],
                "to": ids[xy(points[-1])],
                "numLanes": "1",
                "speed": str(limit),
                "width": "3.5",
                "spreadType": "center",
                "shape": " ".join(map(xy, points)),
            },
        )
    write(nd, NET / "baoan.nod.xml")
    write(ed, NET / "baoan.edg.xml")
    subprocess.run(
        [
            "netconvert",
            "-n",
            "baoan.nod.xml",
            "-e",
            "baoan.edg.xml",
            "-o",
            "baoan.net.xml",
            "--no-internal-links",
            "--no-turnarounds",
            "--offset.disable-normalization",
            "--precision",
            "7",
        ],
        cwd=NET,
        check=True,
    )
    net = et.parse(NET / "baoan.net.xml").getroot()
    # Restore sub-metre arc sampling and avoid artificial gaps from automatic junction trimming.
    for edge in net.findall("edge"):
        pts = segments[edge.get("id")]
        lane = edge.find("lane")
        lane.set("shape", " ".join(map(xy, pts)))
        lane.set("length", f"{LineString(pts).length:.7f}")
    write(net, NET / "baoan.net.xml")
    for i, route in enumerate(routes, 1):
        root = et.Element("routes")
        et.SubElement(
            root,
            "vType",
            id="passenger",
            vClass="passenger",
            length=str(L),
            width=str(W),
            minGap="2.5",
            carFollowModel="IDM",
            sigma="0",
            speedFactor="1",
            speedDev="0",
            accel="1.7",
            decel="2.2",
            emergencyDecel="4.5",
            tau="1.0",
            maxSpeed=str(V),
        )
        et.SubElement(root, "route", id=f"R{i}", edges=route)
        car = et.SubElement(
            root,
            "vehicle",
            id="ego",
            type="passenger",
            route=f"R{i}",
            depart="0",
            departSpeed="0",
            departPos=str(L / 2),
        )
        et.SubElement(car, "stop", lane=route.split()[-1] + "_0", endPos="-1", duration="1")
        write(root, NET / f"R{i}.rou.xml")
        cfg = et.Element("configuration")
        inp = et.SubElement(cfg, "input")
        et.SubElement(inp, "net-file", value="baoan.net.xml")
        et.SubElement(inp, "route-files", value=f"R{i}.rou.xml")
        time = et.SubElement(cfg, "time")
        et.SubElement(time, "step-length", value=str(DT))
        write(cfg, NET / f"R{i}.sumocfg")


def run():
    for r in range(1, 7):
        cmd = [
            "sumo",
            "-c",
            f"R{r}.sumocfg",
            "--seed",
            "42",
            "--precision",
            "7",
            "--fcd-output.acceleration",
            "--no-step-log",
            "--duration-log.disable",
            "--time-to-teleport",
            "-1",
            "--fcd-output",
            str(RAW / f"R{r}.fcd.xml"),
            "--tripinfo-output",
            str(RAW / f"R{r}.trip.xml"),
        ]
        job = subprocess.run(cmd, cwd=NET, capture_output=True, text=True, check=False)
        (RAW / f"R{r}.log").write_text(job.stdout + job.stderr)
        if job.stderr:
            print(job.stderr[:600])
        job.check_returncode()
        frames = []
        for ts in et.parse(RAW / f"R{r}.fcd.xml").iterfind("timestep"):
            car = ts.find("vehicle")
            if car is None:
                continue
            x, y, v, a, theta = [
                float(car.get(q)) for q in ("x", "y", "speed", "acceleration", "angle")
            ]
            h = math.radians(90 - theta)
            frames.append(
                [
                    float(ts.get("time")),
                    round(x - L / 2 * math.cos(h), 7),
                    round(y - L / 2 * math.sin(h), 7),
                    v,
                    a,
                    theta,
                    car.get("lane")[:-2],
                    x,
                    y,
                ]
            )
            if len(frames) > 2 and v < 0.01:
                break
        with (TR / f"R{r}.csv").open("w") as stream:
            w = csv.writer(stream, lineterminator="\n")
            w.writerow(["t", "x", "y", "speed", "accel", "angle", "edge", "front_x", "front_y"])
            w.writerows(frames)
        v = np.array([q[3] for q in frames])
        a = np.array([q[4] for q in frames])
        angle = np.unwrap(np.radians([q[5] for q in frames]))
        print(
            r,
            frames[-1][:7],
            v.max(),
            a.min(),
            a.max(),
            max(abs(np.diff(angle) * v[1:] / DT)),
            max(abs(np.diff(angle))) * 180 / math.pi,
        )


if __name__ == "__main__":
    for folder in (NET, RAW, TR, OUT):
        folder.mkdir(exist_ok=True)
    network()
    run()
