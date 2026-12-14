"""Controlled R2 following scenario. No edits to the accepted SUMO network."""

import math
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from summary import save

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / "local/continuous/blockage"
LENGTH, WIDTH, HEIGHT = 10.0, 2.5, 3.8


def main():
    WORK.mkdir(exist_ok=True, parents=True)
    routes = ET.parse(ROOT / "network/R2.rou.xml").getroot()
    kind = ET.Element(
        "vType",
        id="box",
        vClass="truck",
        length=str(LENGTH),
        width=str(WIDTH),
        height=str(HEIGHT),
        carFollowModel="IDM",
        sigma="0",
        speedFactor="1",
        speedDev="0",
        accel="1.1",
        decel="2",
        emergencyDecel="5",
        tau="1",
        maxSpeed="9",
    )
    routes.insert(0, kind)
    lead = ET.Element(
        "vehicle", id="lead", type="box", route="R2", depart="0", departSpeed="0", departPos="30"
    )
    routes.insert(list(routes).index(routes.find("vehicle")), lead)
    ET.ElementTree(routes).write(WORK / "follow.xml")
    subprocess.run(
        [
            "sumo",
            "-n",
            str(ROOT / "network/baoan.net.xml"),
            "-r",
            "follow.xml",
            "--seed",
            "42",
            "--step-length",
            "0.1",
            "--precision",
            "7",
            "--fcd-output",
            "fcd.xml",
            "--collision-output",
            "collisions.xml",
            "--time-to-teleport",
            "-1",
            "--no-step-log",
            "--duration-log.disable",
        ],
        cwd=WORK,
        check=True,
    )
    assert not ET.parse(WORK / "collisions.xml").findall("collision")
    rows = []
    for ts in ET.parse(WORK / "fcd.xml").iterfind("timestep"):
        vehicles = {x.get("id"): x for x in ts.findall("vehicle")}
        if not {"ego", "lead"} <= set(vehicles):
            continue
        row = {"t": float(ts.get("time"))}
        for key, length in [("ego", 4.8), ("lead", LENGTH)]:
            x, y, speed, angle = [
                float(vehicles[key].get(field)) for field in ["x", "y", "speed", "angle"]
            ]
            yaw = math.radians(90 - angle)
            for field, value in zip(
                ["x", "y", "speed", "yaw"],
                [x - length / 2 * math.cos(yaw), y - length / 2 * math.sin(yaw), speed, yaw],
            ):
                row[key + "_" + field] = round(value, 8)
        distance = math.hypot(row["lead_x"] - row["ego_x"], row["lead_y"] - row["ego_y"])
        assert distance > (LENGTH + 4.8) / 2 and row["t"] == len(rows) / 10
        rows.append(row)
    assert len(rows) > 200
    save(HERE / "traffic.csv", rows)
    print("Paired poses", len(rows), rows[-1])


if __name__ == "__main__":
    main()
