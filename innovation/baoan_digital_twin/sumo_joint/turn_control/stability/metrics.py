"""Paired packet-study checks, usable offline without ns-3."""

import csv
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent / "results"
R3 = "R3_turn1"
CASES = [R3, "R4_turn2", "R6_turn2", "R4_turn1"]
ROUTES = [f"R{i}" for i in range(1, 7)]
BENDS = [f"R{i}_turn{j}" for i, j in [(1, 1), (3, 1), (4, 1), (4, 2), (5, 1), (6, 1), (6, 2)]]
BEST = "COST29887"
ABL = "COST13503"
FOCUS = ["LINK63", "RSSI", "GUARD", BEST]
METHODS = ["DIST", *FOCUS]
DEV = range(181, 184)
REPEAT = range(171, 181)
CHECK = range(191, 196)
FULL = range(201, 206)
STUDIES = {
    "pilot": ["GUARD", "RSSI", "LINK63", "COST191", "COST447", "COST703", "COST959"],
    "adaptive": ["LINK63", "COST1471", "COST3263", "COST5311", "COST5567"],
    "burst": ["LINK63", "COST13503", BEST, "COST46271", "COST62655"],
}


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def avg(rows, key):
    return mean(float(r[key]) for r in rows)


def gate(rows, focus=False, candidate=BEST):
    def value(k, metric, cases=(R3,)):
        return avg([r for r in rows if r["method"] == k and r["case"] in cases], metric)

    for base in ("RSSI", "GUARD"):
        for metric in ("turn_decoded", "decoded", "repair_tx", "complete"):
            n, b = value(candidate, metric), value(base, metric)
            ok = n < b if metric == "repair_tx" else n >= b if metric == "complete" else n > b
            if not ok:
                raise ValueError((R3, base, metric, n, b))
    if focus:
        for label in CASES[1:3]:
            assert value(candidate, "turn_decoded", [label]) >= value(
                "LINK63", "turn_decoded", [label]
            ), label
        for metric in ("switches", "repair_tx"):
            assert value(candidate, metric, CASES) < value("LINK63", metric, CASES), metric


def validate(rows, seeds, cases, methods):
    expected = {
        (label, str(seed), method) for label in cases for seed in seeds for method in methods
    }
    clocks = {}
    for r in rows:
        label = r["case"]
        expected.remove((label, r["run"], r["method"]))
        t = float(r["deadline_s"])
        assert clocks.setdefault(label, (r["offset_s"], t)) == (r["offset_s"], t)
        n = int(r["decoded"])
        assert 0 <= n <= int(r["unique"]) <= int(r["issued"]) <= 65536
        assert int(r["complete"]) == (n == 65536)
        assert abs(n / 65536 * 100 - float(r["decoded_pct"])) < 1e-6
        assert abs(n * 2176 * 8 / (t - 3.16) / 1e6 - float(r["goodput_mbps"])) < 1e-6
        assert float(r["last_tx_s"]) < t and 0 < int(r["sent_bytes"]) <= 150000000
        assert int(r["sent_bytes"]) % 2208 == 0 and r["sites"].count("-") == int(r["switches"])
        assert 0 <= int(r["repair_tx"]) <= int(r["repair_frames"])
        assert 2208 * int(r["repair_tx"]) <= int(r["sent_bytes"])
        if label in BENDS:
            assert t == 22.5 and 0 < int(r["turn_decoded"]) <= n and int(r["turn_reports"]) > 0
        else:
            assert not r["turn_decoded"]
        for key in ["binary", "packet_sha256"]:
            assert len(bytes.fromhex(r[key])) == 32
    assert not expected


def study(name, seeds, cases, methods):
    rows = read(name)
    validate(rows, seeds, cases, methods)
    return rows


def preflight():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    repeat = study("repeat", REPEAT, [R3], FOCUS + ["COST13503"])
    confirm = study("confirm", CHECK, CASES, FOCUS)
    gate(repeat)
    gate(confirm, focus=True)
    assert len({r["binary"] for r in repeat + confirm if r["method"] == BEST}) == 1
    return repeat, confirm


def report(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in row.items()} for row in rows], name


FILTER = "COST95423"
LATCH = "COST226495"
FRESH = range(211, 216)
FINAL = ["LINK63", "RSSI", "GUARD", LATCH]


def filtered():
    repeat, confirm = preflight()
    old = study("filter_repeat", REPEAT, [R3], [FILTER, LATCH])
    gate(repeat + old, candidate=LATCH)
    check = study("filter_check", CHECK, CASES, [LATCH])
    gate(confirm + check, focus=True, candidate=LATCH)
    return old, check
