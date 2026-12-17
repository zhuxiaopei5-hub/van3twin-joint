"""Run matched admission and site tests with a separate, versioned cache."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor

from channels import INPUT, ready, sha, signature
from continuous.stream_audit import check, load
from experiment import job, stream
from joint import cases
from layout import OUT, WORK
from summary import save
from turn_build import ROOT

BASE = "COST226495"
ARMS = {
    "base": ("base", 0, 0),
    "scan": ("base", 1, 0),
    "pc": ("pc", 0, 0),
    "pc_scan": ("pc", 1, 0),
    "ap": ("ap", 0, 0),
    "both": ("both", 0, 0),
    "age": ("base", 0, 650),
    "both_age": ("both", 0, 650),
}


def single(args):
    case, seed, p, method, arm, path, turns = args
    label = case["label"]
    layout, wide, wait = ARMS[arm]
    inp = INPUT / label if layout == "base" else WORK / layout
    assert layout == "base" or label == "R5"
    option = {"input": inp, "wide": wide, "wait": wait, "arm": arm}
    row = job((case, seed, method, path, True), period_ms=p, service=option)
    d = ROOT / row["binary"][:16] / str(p) / str(seed) / label / arm / method
    row.update(
        arm=arm,
        wait_ms=wait,
        wide=wide,
        channel=signature(inp)["channels.csv"],
        admissions=sha(d / "admission.csv"),
    )
    return audit(row, d, turns)


def audit(row, d, turns, *, ordering=None):
    p = row["period_ms"]
    wait = row["wait_ms"]
    src = []
    grants = [
        r
        for r in load(d, "packets.csv")
        if r["event"] == "WIRE_TX" and r["kind"] == "5" and int(r["target"])
    ]
    admissions = load(d, "admission.csv")
    if ordering is not None:
        src = ordering(row, d, grants, admissions)
        assert len(src) == len(admissions) == row["issued"] // 600
        row.update(skipped=0, unserved=row["generated"] // 600 - len(src))
        return audit_admitted(row, d, turns, src)
    next_id = 0
    for g in grants:
        t = float(g["time_s"])
        count = int(g["bitmap"]) // 600
        released = 1 + (round(t * 1000, 5) - 3160) // p
        if wait:
            while (
                next_id + count < released and int(round(t * 1000, 5)) > 3160 + next_id * p + wait
            ):
                next_id += 1
        for _ in range(count):
            a = admissions[len(src)]
            assert int(a["transport"]) == len(src) and float(a["time_s"]) == t
            assert int(a["released"]) == released and int(a["source"]) == next_id < released
            src.append(next_id)
            next_id += 1
    assert len(src) == len(admissions) == row["issued"] // 600
    row.update(skipped=next_id - len(src), unserved=row["generated"] // 600 - next_id)
    return audit_admitted(row, d, turns, src)


def audit_admitted(row, d, turns, src):
    windows = check(row, turns, directory=d, source=src)
    for w in windows:
        w.update(arm=row["arm"])
    packets = load(d, "packets.csv")
    end = float(row["deadline_s"])
    row["last5_decoded"] = sum(
        r["event"] == "DECODE_DONE" and end - 5 < float(r["time_s"]) <= end for r in packets
    )
    row["last5_reports"] = sum(
        r["event"] == "PC5_RX" and r["kind"] == "3" and end - 5 < float(r["time_s"]) <= end
        for r in packets
    )
    row["last5_probes_rx"] = sum(
        r["event"] == "PROBE_RX" and end - 5 < float(r["time_s"]) <= end for r in packets
    )
    return row, windows


def run(name, plan):
    rows = ready()
    info = {x["label"]: x for x in cases(rows)}
    bends = {"R" + str(r["route"]): r["turns"] for r in rows}
    paths = {label: stream(info[label]) for label in sorted({x[0] for x in plan})}
    args = [
        (info[label], seed, p, m, arm, paths[label], bends[label])
        for label, seed, p, m, arm in plan
    ]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
        out = list(pool.map(single, args))
    data = [x[0] for x in out]
    turns = [r for x in out for r in x[1]]
    save(OUT / (name + ".csv"), data)
    if turns:
        save(OUT / (name + "_turns.csv"), turns)
    for r in data[:18]:
        print(
            *[
                r[k]
                for k in [
                    "case",
                    "period_ms",
                    "arm",
                    "goodput_mbps",
                    "ontime_pct",
                    "skipped",
                    "repair_tx",
                    "tail_s",
                    "tail_blocks",
                    "last5_decoded",
                    "last5_reports",
                    "last5_probes_rx",
                ]
            ]
        )
    return data


def pilot():
    return run(
        "pilot",
        [("R5", 271, p, BASE, a) for p in [200, 150] for a in ARMS]
        + [("R3", 271, p, BASE, a) for p in [200, 150] for a in ["base", "age"]],
    )


def study():
    data = pilot()
    for p in (150, 200):
        subset = {(r["case"], r["arm"]): r for r in data if r["period_ms"] == p}
        for road in ["R3", "R5"]:
            assert subset[road, "age"]["ontime_pct"] > subset[road, "base"]["ontime_pct"]
        assert (
            subset["R5", "both"]["tail_blocks"] > 0 and subset["R5", "both_age"]["tail_blocks"] > 0
        )
    seeds = range(281, 286)
    # All physical layouts are tested separately from the queue intervention.
    plan = [("R5", s, p, BASE, a) for s in seeds for p in [150, 200] for a in ARMS]
    plan += [
        ("R5", s, p, m, "both_age") for s in seeds for p in [150, 200] for m in ["DIST", "RSSI"]
    ]
    run("r5", plan)
    run(
        "routes",
        [
            (road, s, p, BASE, a)
            for s in seeds
            for p in [150, 200]
            for road in ["R1", "R2", "R3", "R4", "R5", "R6"]
            for a in ["base", "age"]
        ],
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if "study" in sys.argv:
        study()
    else:
        pilot()
