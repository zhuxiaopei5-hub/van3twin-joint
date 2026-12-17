"""Recalculate reported means without MATLAB, SUMO or ns-3."""

import csv
import statistics

SEEDS = [141, 142, 143]
N = 65536


def save(target, rows):
    with target.open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def summarize(root, rows, write=False):
    keys = {(r["case"], int(r["run"]), r["method"]): r for r in rows}
    plans = [f"R{i}" for i in range(1, 7)] + [
        f"R{i}_turn{j}" for i, j in [(1, 1), (3, 1), (4, 1), (4, 2), (5, 1), (6, 1), (6, 2)]
    ]
    assert len(rows) == len(keys) == 156 and len({r["binary"] for r in rows}) == 1
    summary = []
    for case in plans:
        for method in ["DIST", "RSSI", "T7", "EKF"]:
            group = [keys[case, k, method] for k in SEEDS]
            result = {
                "case": case,
                "method": method,
                "n": len(group),
                "completed": sum(int(r["complete"]) for r in group),
            }
            for field in [
                "decoded_pct",
                "goodput_mbps",
                "switches",
                "sent_bytes",
                "turn_decoded",
                "turn_reports",
            ]:
                result[field] = (
                    round(statistics.mean(float(r[field]) for r in group), 5)
                    if group[0][field] != ""
                    else ""
                )
            summary.append(result)
    if write:
        save(root / "summary.csv", summary)
    else:
        with (root / "summary.csv").open() as f:
            assert list(csv.DictReader(f)) == [{k: str(v) for k, v in r.items()} for r in summary]
    return summary
