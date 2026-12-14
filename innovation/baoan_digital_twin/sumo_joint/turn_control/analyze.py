"""Recompute the summaries and verify the pairings using only the Python standard library."""

import csv
import statistics
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "results"
FIELDS = [
    "decoded_pct",
    "goodput_mbps",
    "switches",
    "grants",
    "single",
    "repairs",
    "repair_frames",
    "probes",
    "sent_bytes",
    "turn_decoded",
    "turn_reports",
]
LEFT = ["R3_turn1", "R4_turn2"]


def read(key):
    with (OUT / (key + ".csv")).open() as f:
        return list(csv.DictReader(f))


def handle(key, rows, write):
    if write:
        with (OUT / (key + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(key) == [{k: str(v) for k, v in r.items()} for r in rows], key


def average(rows, k):
    return round(statistics.mean(float(r[k]) for r in rows), 6)


def summarize(label, rows):
    result = {
        "group": label,
        "method": rows[0]["method"],
        "n": len(rows),
        "completed": sum(int(r["complete"]) for r in rows),
    }
    for k in FIELDS:
        result[k] = average(rows, k) if rows[0][k] else ""
    result["payload_per_sent_pct"] = round(
        217600 * sum(int(r["decoded"]) for r in rows) / sum(int(r["sent_bytes"]) for r in rows), 4
    )
    return result


def validate(key, labels, seeds, methods):
    rows = read(key)
    expected = {(l, i, k) for l in labels for i in seeds for k in methods}
    assert len(expected) == len(rows)
    for r in rows:
        expected.remove((r["case"], int(r["run"]), r["method"]))
        t = float(r["deadline_s"])
        n = int(r["decoded"])
        assert 0 <= n <= int(r["unique"]) <= int(r["issued"]) <= 65536
        assert (n == 65536) == bool(int(r["complete"]))
        assert abs(100 * n / 65536 - float(r["decoded_pct"])) < 1e-6
        assert abs(n * 2176 * 8 / 1e6 / (t - 3.16) - float(r["goodput_mbps"])) < 1e-6
        assert int(r["sent_bytes"]) % 2208 == 0 and 0 < int(r["sent_bytes"]) <= 150000000
        assert len(bytes.fromhex(r["packet_sha256"])) == 32
        assert float(r["last_tx_s"]) < t and int(r["switches"]) == r["sites"].count("-")
        if "turn" in r["case"]:
            assert t == 22.5 and int(r["turn_reports"]) > 0 and 0 < int(r["turn_decoded"]) <= n
    for label in LEFT:
        if "GUARD" not in methods:
            continue
        a = {k: [r for r in rows if r["case"] == label and r["method"] == k] for k in methods}
        for k in ["EKF", "RSSI"]:
            assert average(a["GUARD"], "decoded_pct") > average(a[k], "decoded_pct")
            assert average(a["GUARD"], "complete") >= average(a[k], "complete")
    return rows


def main(write):
    if not __debug__:
        raise RuntimeError("Do not disable assertions")
    methods = ["DIST", "RSSI", "EKF", "GUARD"]
    seeds = range(161, 166)
    labels = [f"R{i}" for i in range(1, 7)] + [
        f"R{i}_turn{j}" for i, j in [(1, 1), (3, 1), (4, 1), (4, 2), (5, 1), (6, 1), (6, 2)]
    ]
    for key, ids in [("guard_pilot", range(141, 144)), ("guard_check", range(151, 156))]:
        validate(key, LEFT, ids, methods[1:])
    held = validate("holdout", LEFT, seeds, methods[1:] + ["TURN", "NO_INTENT", "NO_BATCH"])
    abl = validate("ablation", LEFT, seeds, ["BRAKE", "SEPARATE"])
    rows = validate("full", labels, seeds, methods)
    assert all(r in rows for r in held if r["method"] in methods)
    assert len({r["binary"] for r in rows + held + abl if r["method"] not in methods[:3]}) == 1
    assert len({r["binary"] for r in rows if r["method"] in methods[:3]}) == 1
    summary = []
    pairs = []
    for label in ["full", "turn", *labels]:
        group = [
            r
            for r in rows
            if (
                label == r["case"]
                or (label == "turn" and "_turn" in r["case"])
                or (label == "full" and "_turn" not in r["case"])
            )
        ]
        for k in methods:
            sub = [r for r in group if r["method"] == k]
            summary.append(summarize(label, sub))
            if k == "GUARD":
                continue
            ids = {(r["run"], r["case"]): r for r in sub}
            new = [r for r in group if r["method"] == "GUARD"]
            delta = [int(r["decoded"]) - int(ids[r["run"], r["case"]]["decoded"]) for r in new]
            pairs.append(
                {
                    "group": label,
                    "control": k,
                    "delta_pp": round(statistics.mean(delta) * 100 / 65536, 5),
                    "wins": sum(v > 0 for v in delta),
                    "ties": delta.count(0),
                    "losses": sum(v < 0 for v in delta),
                }
            )
    handle("summary", summary, write)
    handle("pairs", pairs, write)
    handle(
        "focus",
        [
            summarize(l, [r for r in held + abl if r["method"] == k and r["case"] == l])
            for l in LEFT
            for k in ["EKF", "RSSI", "GUARD", "BRAKE", "SEPARATE", "TURN", "NO_INTENT", "NO_BATCH"]
        ],
        write,
    )
    print(
        "Passed three paired gates. Verified 260 full-study records including 30 reused focus runs."
    )
    for g in summary[:8]:
        print(
            g["group"],
            g["method"],
            g["decoded_pct"],
            g["goodput_mbps"],
            g["completed"],
            g["switches"],
        )


if __name__ == "__main__":
    main("--write" in sys.argv)
