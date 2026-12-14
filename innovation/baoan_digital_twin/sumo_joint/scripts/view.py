"""Generate a self-contained viewer with the actual SUMO trajectory and grant events."""

import csv
import json

import mobility as m
from channels import POS, SITES
from geometry import ROOT, mp
from joint import METHODS, RUNS, cases
from validate import gate, track


def replay(case, method):
    d = RUNS / "141" / case["label"] / method
    changes = []
    blocks = []
    site = None
    with (d / "packets.csv").open() as f:
        for row in csv.DictReader(f):
            t = float(row["time_s"])
            if t > case["seconds"]:
                continue
            if row["event"] == "WIRE_TX" and int(row["target"]):
                n = SITES[int(row["target"])]
                if site != n:
                    changes.append([t, n])
                    site = n
            if row["event"] == "DECODE_DONE":
                blocks.append([t, min(600, 65536 - int(row["chunk"]))])
    return [changes, blocks]


def main():
    info = gate()
    geo = json.loads((ROOT / "inputs/geometry.json").read_text())
    data = {
        "buildings": [o["rings"] for o in geo["buildings"]],
        "roads": [list(zip(r["x"], r["y"])) for r in mp["roads"]],
        "sites": {SITES[n]: p[:2] for n, p in POS.items()},
        "routes": {},
        "cases": {},
    }
    for r in info:
        q = track(r["route"])
        data["routes"][r["route"]] = {
            "turns": r["turns"],
            "samples": [
                [round(v, 3) for v in (s.x, s.y, s.speed * 3.6, s.accel, s.angle)]
                + [int(s.edge == "stadium_spur")]
                for s in q
            ],
        }
    for case in cases(info):
        data["cases"][case["label"]] = {
            **case,
            "results": {method: replay(case, method) for method in METHODS},
        }
    template = (m.ROOT / "scripts/view.html").read_text()
    (m.ROOT / "replay.html").write_text(
        template.replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
    )


if __name__ == "__main__":
    main()
