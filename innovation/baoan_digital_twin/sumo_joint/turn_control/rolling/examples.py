"""Post-test diagnosis of the largest high-load P95 and low-load block losses."""

import sys
from math import ceil

from replay_due import positions
from trace_audit import directory, table
from verify_due import key
from verify_rolling import export, matched, read


def select():
    rows = matched("routes")
    records = {(key(x), x["arm"]): x for x in rows}
    focus = {}
    for p, f, sign in [("150", "p95_ms", 1), ("200", "ontime", -1)]:
        cases = [key(x) for x in rows if x["period_ms"] == p and x["arm"] == "rolling"]
        k = max(
            cases,
            key=lambda i: (
                sign * (float(records[i, "rolling"][f]) - float(records[i, "loss"][f]))
            ),
        )
        for a in ("loss", "rolling"):
            focus[k, a] = records[k, a]
    return focus


def generate():
    result = []
    for r in select().values():
        p = int(r["period_ms"])
        ids = table(directory(r) / "admission.csv")
        _, dec = positions(r)
        delays = sorted(
            (t - 3160 - p * int(ids[i]["source"]), i) for i, t in dec.items()
        )
        rank = ceil(0.95 * len(delays))
        for k, (d, j) in enumerate(delays, 1):
            result.append(
                {
                    **{f: r[f] for f in ("case", "run", "period_ms", "arm", "binary")},
                    "rank": k,
                    "p95_rank": rank,
                    "slot": j,
                    "source": ids[j]["source"],
                    "issued_ms": round(float(ids[j]["time_s"]) * 1000, 3),
                    "decoded_ms": round(dec[j], 3),
                    "delay_ms": round(d, 3),
                }
            )
    export("routes_examples", result, True)


def check():
    rows = read("routes_examples")
    records = select()
    assert {(key(x), x["arm"]) for x in rows} == set(records)
    clocks = {}
    for (k, a), r in records.items():
        part = [x for x in rows if key(x) == k and x["arm"] == a]
        n = int(r["decoded"]) // 600
        rank = ceil(0.95 * n)
        assert (
            len(part)
            == len({x["source"] for x in part})
            == len({x["slot"] for x in part})
            == n
        )
        assert float(part[rank - 1]["delay_ms"]) == float(r["p95_ms"])
        assert sum(
            int(x["source"]) < int(r["eligible"]) and float(x["delay_ms"]) <= 1000
            for x in part
        ) == int(r["ontime"])
        for i, x in enumerate(part, 1):
            assert (
                int(x["rank"]) == i
                and int(x["p95_rank"]) == rank
                and x["binary"] == r["binary"]
            )
            born = 3160 + int(x["source"]) * int(k[1])
            assert born <= float(x["issued_ms"]) <= float(x["decoded_ms"])
            assert round(float(x["decoded_ms"]) - born, 3) == float(x["delay_ms"])
            assert i == 1 or float(part[i - 2]["delay_ms"]) <= float(x["delay_ms"])
            assert clocks.setdefault((k, x["slot"]), x["decoded_ms"]) == x["decoded_ms"]
        assert len([v for v in clocks if v[0] == k]) == n


if __name__ == "__main__":
    if "--traces" in sys.argv:
        generate()
    check()
