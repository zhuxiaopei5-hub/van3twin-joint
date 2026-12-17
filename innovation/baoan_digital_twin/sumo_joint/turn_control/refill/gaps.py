"""Count service gaps from the RSU clocks in either matched study."""

import csv
import sys
from pathlib import Path
from statistics import mean

from continuous.stream_audit import load
from effects import directory
from summary import save
from turn_build import sha

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def measure(r):
    d = directory(r)
    assert sha(d / "packets.csv") == r["packet_sha256"]
    decisions = load(d, "decisions.csv")
    grants = {g["seq"]: g for g in load(d, "exit.csv")}
    actions = load(d, "action.csv")
    report_times = {}
    weak_repairs = 0
    refills = 0
    packets = load(d, "packets.csv")
    p = float(r["period_ms"]) / 1000
    start = 3.16
    windows = []
    active = None
    eligible = 0
    for x in packets:
        t = float(x["time_s"])
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            report_times[x["seq"]] = t
        if x["event"] == "WIRE_TX" and int(x["target"]):
            if active:
                windows.append((active, t))
                active = None
            if x["kind"] == "8" and not int(actions[int(x["seq"]) // 8192]["limit"]):
                weak_repairs += int(x["bitmap"])
            if x["kind"] == "5":
                g = grants[x["seq"]]
                delayed = t - report_times[x["seq"]] > 1e-6
                refills += delayed
                # Normal grants reserve an extra two frame times per block.
                pace = 610 if delayed else 612
                assert int(x["bitmap"]) == 600 * int(g["limit"])

                active = (
                    t
                    + 0.012
                    + (int(g["prefix"]) + pace * int(g["limit"])) * 243.734286969e-6
                )
                active = max(
                    active, start + p * (int(g["issued"]) // 600 + int(g["limit"]))
                )
        if (
            active
            and x["event"] == "PC5_RX"
            and x["kind"] == "3"
            and 0 < active - t < 0.1
        ):
            a = decisions[int(x["seq"]) // 8192]
            if int(a["site"]) and float(a["rssi"]) >= -64:
                eligible += 1
    assert refills == int(r.get("refills", 0))
    assert weak_repairs <= int(r["repair_tx"])
    return {
        "zero_limit_repair_frames": weak_repairs,
        "case": r["case"],
        "run": r["run"],
        "period_ms": r["period_ms"],
        "arm": r["arm"],
        "issued_blocks": int(r["issued"]) // 600,
        "zero": sum(int(x["limit"]) == 0 and int(x["site"]) > 0 for x in actions),
        "single": r["single"],
        "grants": r["grants"],
        "short_gaps": sum(0 < t - a <= 0.1 for a, t in windows),
        "short_gap_ms": round(
            1000 * sum(t - a for a, t in windows if 0 < t - a <= 0.1), 3
        ),
        "long_gap_ms": round(1000 * sum(t - a for a, t in windows if t - a > 0.1), 3),
        "strong_reports": eligible,
        "decoded": int(r["decoded"]) // 600,
        "repairs": r["repair_tx"],
    }


if __name__ == "__main__":
    current = "--current" in sys.argv
    path = OUT if current else HERE.parent / "net_gain/results"
    arms = ["net", "joint", "wide"] if current else ["net", "joint"]
    with (path / "routes.csv").open() as f:
        data = [measure(r) for r in csv.DictReader(f) if r["arm"] in arms]
    save(OUT / ("timing.csv" if current else "diagnosis.csv"), data)
    for p in ("150", "200"):
        for k in arms:
            rows = [x for x in data if x["arm"] == k and x["period_ms"] == p]
            print(
                p,
                k,
                {
                    j: round(mean(float(x[j]) for x in rows), 2)
                    for j in rows[0]
                    if j not in ("case", "run", "period_ms", "arm")
                },
            )
