"""Verify committed inputs and recompute statistics without any simulation dependencies."""

import csv
import hashlib
import json
import statistics
from pathlib import Path

from summary import N, summarize

J = Path(__file__).resolve().parents[1]
OUT = J / "results"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads((OUT / p).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    gate = read("validation.json")
    assert gate["passed"] == 6 and len(gate["routes"]) == 6
    for name, digest in gate["sha256"].items():
        assert sha(J.parent / name) == digest, name
    data = J.parents[2] / "LBS_reproduction/lbs_handover/data"
    for name, digest in json.loads((J.parent / "results/map_check.json").read_text())[
        "map_sha256"
    ].items():
        assert sha((J.parent / "inputs" if name == "lbs.json" else data) / name) == digest
    channels = read("channels.json")
    radar = read("radar.json")
    assert channels["validation"] == radar["validation"] == sha(OUT / "validation.json")
    for i, (r, turns) in enumerate(zip(gate["routes"], ("R", "", "L", "RL", "R", "RR")), 1):
        assert r["route"] == i and "".join(t["direction"] for t in r["turns"]) == turns
        assert r["clearance_lower_m"] > 0 and r["lateral_peak"] < 2.5
        assert r["frames"] == channels["routes"][str(i)]["samples"] == round(10 * r["seconds"]) + 1
        assert radar["routes"][str(i)]["blocks"] == round(r["seconds"] * 50) - 1
    with (OUT / "runs.csv").open() as f:
        rows = list(csv.DictReader(f))
    summarize(OUT, rows)
    for r in rows:
        n = int(r["decoded"])
        deadline = float(r["deadline_s"])
        case = r["case"]
        src = gate["routes"][int(case[1]) - 1]
        if "_turn" in case:
            turn = src["turns"][int(case[-1]) - 1]
            assert deadline == 22.5 and abs(turn["start"] - 9.2 - float(r["offset_s"])) < 1e-7
            assert 0 <= int(r["turn_decoded"]) <= n and 0 <= int(r["turn_reports"]) <= int(
                r["pc5_rx"]
            )
        else:
            assert src["seconds"] == deadline and not r["turn_decoded"]
        assert int(r["complete"]) == int(n == N) and n <= int(r["unique"]) <= int(r["issued"]) <= N
        assert (
            abs(n * 100 / N - float(r["decoded_pct"])) < 1e-6
            and abs(n * 2176 * 8 / (deadline - 3.16) / 1e6 - float(r["goodput_mbps"])) < 1e-6
        )
        assert 0 < int(r["sent_bytes"]) <= 150000000 and int(r["sent_bytes"]) % 2208 == 0
        assert int(r["switches"]) == r["sites"].count("-") and float(r["last_tx_s"]) < deadline
        assert len(bytes.fromhex(r["packet_sha256"])) == 32
    print("6 routes / 7 turns / 156 ns-3 records OK (offline)")
    for focused in [False, True]:
        for method in ["DIST", "RSSI", "T7", "EKF"]:
            group = [r for r in rows if ("turn" in r["case"]) == focused and r["method"] == method]
            print(
                "turn" if focused else "full",
                method,
                len(group),
                round(statistics.mean(float(r["decoded_pct"]) for r in group), 4),
                sum(int(r["complete"]) for r in group),
            )


if __name__ == "__main__":
    main()
