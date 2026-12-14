"""Paired passing-truck stress test. Only the ego trajectory is from SUMO."""

import math
import shutil
from pathlib import Path

from channels import POS, signature
from continuous.stream_audit import load
from layout import WORK
from moving import scene
from paired_rt import dr
from shadow import intersects
from summary import save
from traffic import HERE as TRAFFIC

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def poses(label):
    rows = load(TRAFFIC, "traffic.csv")
    if label == "truck":
        return rows
    # A parallel, synthetic right lane, fixed relative speed. This is not
    # a three-dimensional map or a SUMO lane assertion.
    gap = {"pass45": 45.0, "pass70": 70.0}[label]
    yaw = float(rows[0]["ego_yaw"])
    u, v = math.cos(yaw), math.sin(yaw)
    for r in rows:
        delta = 2.5 * float(r["t"]) - gap
        x = float(r["ego_x"]) + delta * u + 3.5 * v
        y = float(r["ego_y"]) + delta * v - 3.5 * u
        r.update(lead_x=x, lead_y=y, lead_yaw=yaw, lead_speed=float(r["ego_speed"]) + 2.5)
    return rows


def prepare(label):
    rows = poses(label)
    d = WORK / label
    d.mkdir(parents=True, exist_ok=True)
    ys = []
    for tick in range(316, 5050, 10):
        r = rows[tick // 10]
        assert 0 <= tick / 100 - float(r["t"]) < 0.101
        values = [
            sum(1 << (i - 2) for i in range(2, 7) if intersects(r, POS[i], h / 10))
            for h in range(11)
        ]
        ys.append((r["t"], *values))
    path = d / "obstacle.txt"
    with path.open("w") as f:
        for y in ys:
            print(*y, file=f)
    return path


def trace(label):
    rows = poses(label)
    d = WORK / label
    if label != "truck":
        save(OUT / (label + "_traffic.csv"), rows)
        dr.set_thread_count(2)
        scene(rows, True, directory=d)
        assert signature(d)["mobility.csv"] == signature(WORK / "truck")["mobility.csv"]
        shutil.copyfile(WORK / "truck/ekf.csv", d / "ekf.csv")
    links = [x for x in load(d, "channels.csv") if x["rx"] == "0" and float(x["time_s"]) <= 50.5]
    static = [
        x
        for x in load(WORK / "clear", "channels.csv")
        if x["rx"] == "0" and float(x["time_s"]) <= 50.5
    ]
    assert len(links) == len(static) == 506 * 6
    pairs = []
    for ref, x in zip(static, links):
        assert (x["tx"], x["time_s"]) == (ref["tx"], ref["time_s"])
        i = int(x["tx"])
        k = round(float(x["time_s"]) * 10)
        blocked = int(ref["los"] == "1" and x["los"] == "0")
        if i > 1:
            assert blocked == int(ref["los"] == "1" and intersects(rows[k], POS[i], 0))
        pairs.append(
            {
                "t": x["time_s"],
                "node": i,
                "clear_db": ref["gain_db"],
                "truck_db": x["gain_db"],
                "clear_los": ref["los"],
                "truck_los": x["los"],
                "blocked": blocked,
            }
        )
    save(OUT / (label + "_links.csv"), pairs)
    print(label, sum(r["blocked"] for r in pairs), flush=True)
    prepare(label)
    (d / "READY").write_text("complete\n")


if __name__ == "__main__":
    for label in ["truck", "pass45", "pass70"]:
        trace(label)
