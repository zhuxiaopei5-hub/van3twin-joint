"""Recompute paired route, turn and tail-coverage summaries offline."""

import csv
import sys
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent / "results"
MODELS = ["DIST", "RSSI", "LINK63", "COST226495", "EXIT23", "EXIT55"]
ROUTES = [f"R{i}" for i in range(1, 7)]
BENDS = {"R1": 1, "R2": 0, "R3": 1, "R4": 2, "R5": 1, "R6": 2}
PERIODS = [150, 200]
RUNS = range(251, 256)
FIELDS = [
    "goodput_mbps",
    "decoded_pct",
    "ontime_pct",
    "p95_ms",
    "switches",
    "repair_tx",
    "retransmit_pct",
    "changed",
    "tail_s",
    "tail_ok",
    "decode_gap_s",
    "tail_blocks",
]
TURN_FIELDS = [
    "goodput_mbps",
    "decoded",
    "source_tx",
    "repair_tx",
    "switches",
    "changed",
    "changed_after",
]


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def report(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def checked(name, routes, seeds, periods=PERIODS, methods=MODELS):
    expected = {
        (case, p, run, m) for case in routes for p in periods for run in seeds for m in methods
    }
    bends = {(case, p, run, m, j + 1) for case, p, run, m in expected for j in range(BENDS[case])}
    data = read(name)
    turns = read(name + "_turns")
    assert len({r["binary"] for r in data}) == (2 if "EXIT119" in methods else 1)
    for r in data:
        end = float(r["deadline_s"])
        p = int(r["period_ms"])
        expected.remove((r["case"], p, int(r["run"]), r["method"]))
        n = (round(end * 1000) - 3160 + p - 1) // p
        assert int(r["generated"]) == 600 * n and n <= 511
        assert 0 < int(r["decoded"]) <= int(r["unique"]) <= int(r["issued"]) <= 600 * n
        assert 0 < int(r["sent_bytes"]) <= int(r["limit_bytes"]) == n * 671 * 2208
        assert int(r["repair_tx"]) <= int(r["repair_frames"]) and int(r["high_index"]) > 0
        assert int(r["sent_bytes"]) == 2208 * (int(r["issued"]) // 600 * 610 + int(r["repair_tx"]))
        assert (
            abs(float(r["goodput_mbps"]) - int(r["decoded"]) * 2176 * 8 / 1e6 / (end - 3.16)) < 1e-6
        )
        assert abs(float(r["decoded_pct"]) - 100 * int(r["decoded"]) / (n * 600)) < 1e-6
        assert int(r["eligible"]) == (round(end * 1000) - 4160) // p + 1
        assert int(r["ontime"]) <= int(r["eligible"]) and int(r["ontime"]) * 600 <= int(
            r["decoded"]
        )
        assert abs(float(r["ontime_pct"]) - int(r["ontime"]) * 100 / int(r["eligible"])) < 1e-6
        assert 0 <= float(r["last_ontime_s"]) <= float(r["last_decode_s"]) <= end
        assert (float(r["last_ontime_s"]) > 0) == (int(r["ontime"]) > 0)
        assert 0 <= float(r["median_ms"]) <= float(r["p95_ms"]) <= end * 1000
        assert int(r["switches"]) == r["sites"].count("-")
        assert (
            abs(float(r["last_tx_s"]) + float(r["tail_s"]) - end) < 1e-6 and float(r["tail_s"]) > 0
        )
        assert int(r["tail_ok"]) == (float(r["last_tx_s"]) > end - 1)
        assert abs(float(r["last_decode_s"]) + float(r["decode_gap_s"]) - end) < 1e-6
        assert 0 <= int(r["tail_blocks"]) <= int(r["decoded"]) // 600
        assert bool(int(r["tail_blocks"])) == (float(r["last_decode_s"]) > end - 1)
        if not r["method"].startswith("EXIT"):
            assert not int(r["changed"])
        if name == "pilot":
            assert int(r["tail_ok"])
    for r in turns:
        bends.remove((r["case"], int(r["period_ms"]), int(r["run"]), r["method"], int(r["turn"])))
        assert int(r["source_tx"]) > 0 and int(r["decoded"]) > 0
        assert (
            abs(
                float(r["goodput_mbps"])
                - int(r["decoded"]) * 2176 * 8 / 1e6 / (float(r["end"]) - float(r["start"]))
            )
            < 1e-6
        )
    assert not expected and not bends
    return data, turns


def summarize(group, rows, fields, stats, pairs):
    for p in PERIODS:
        sub = [r for r in rows if int(r["period_ms"]) == p]
        sets = {}
        for m in MODELS:
            a = [x for x in sub if x["method"] == m]
            sets[m] = {(r["case"], r["run"], r.get("turn")): r for r in a}
            stats.append(
                dict(
                    group=group,
                    period_ms=p,
                    method=m,
                    n=len(a),
                    **{k: round(mean(float(r[k]) for r in a), 6) for k in fields},
                )
            )
        for m in ("EXIT23", "EXIT55"):
            base = sets[m]
            for ctrl, control in sets.items():
                if ctrl == m:
                    continue
                assert base.keys() == control.keys()
                for f in fields:
                    if f in ["changed", "changed_after", "source_tx"]:
                        continue
                    delta = [float(base[k][f]) - float(control[k][f]) for k in base]
                    sign = (
                        1
                        if f
                        in [
                            "goodput_mbps",
                            "decoded_pct",
                            "decoded",
                            "ontime_pct",
                            "tail_ok",
                            "tail_blocks",
                        ]
                        else -1
                    )
                    pairs.append(
                        {
                            "group": group,
                            "period_ms": p,
                            "method": m,
                            "control": ctrl,
                            "metric": f,
                            "delta": round(mean(delta), 6),
                            "better": sum(d * sign > 0 for d in delta),
                            "tied": delta.count(0),
                            "worse": sum(d * sign < 0 for d in delta),
                        }
                    )


def main(write):
    if not __debug__:
        raise RuntimeError("Assertions required")
    pilot, _ = checked("pilot", ["R3", "R6"], [241])
    data, turns = checked("full", ROUTES, RUNS)
    assert pilot[0]["binary"] == data[0]["binary"]
    pairs = []
    routes = []
    windows = []
    summarize("routes", data, FIELDS, routes, pairs)
    for c in ROUTES:
        summarize(c, [r for r in data if r["case"] == c], FIELDS, routes, pairs)
    summarize("turns", turns, TURN_FIELDS, windows, pairs)
    for c in ROUTES:
        for i in range(1, BENDS[c] + 1):
            summarize(
                c + "_turn" + str(i),
                [r for r in turns if r["case"] == c and int(r["turn"]) == i],
                TURN_FIELDS,
                windows,
                pairs,
            )
    report("routes", routes, write)
    report("turns", windows, write)
    report("paired", pairs, write)
    print("Stream accounting verified", len(data), "routes,", len(turns), "turns")
    print("Last second without transmission", sum(int(r["tail_ok"]) == 0 for r in data))
    print("Last second without decoding", sum(int(r["tail_blocks"]) == 0 for r in data))
    if "--require-tail" in sys.argv and any(int(x["tail_ok"]) == 0 for x in data):
        raise SystemExit("FAIL: final-second transmit coverage is incomplete")
    for r in routes[:12]:
        print(*r.values())


def check_bound():
    if not __debug__:
        raise RuntimeError("Assertions required")
    for name, seeds in [("stall", [251]), ("stall_repeat", range(261, 266))]:
        data, _ = checked(name, ["R4"], seeds, [150], ["EXIT55", "EXIT119"])
        for method in ["EXIT55", "EXIT119"]:
            sample = [r for r in data if r["method"] == method]
            print(
                name,
                method,
                "last-second delivery",
                sum(int(x["tail_blocks"]) > 0 for x in sample),
                "/",
                len(sample),
                "mean Mbps",
                round(mean(float(x["goodput_mbps"]) for x in sample), 6),
                "mean repairs",
                mean(int(x["repair_tx"]) for x in sample),
            )


if __name__ == "__main__":
    if "--bound" in sys.argv:
        check_bound()
    else:
        main("--write" in sys.argv)
