"""Compare with an offline schedule subject to each NEW run's own P95."""

import sys
from statistics import mean

from check_bounds import score
from queue_bound import solve
from records import unpack
from replay_capacity import schedule
from verify_capacity import export, matched, read
from verify_due import key


def clock(raw, r):
    g, d = unpack(raw, r)
    p = int(r["period_ms"])
    end = round(float(r["deadline_s"]) * 1000)
    ids, _ = schedule(g, p, end)
    return {
        **{f: r[f] for f in ("case", "period_ms", "run", "eligible", "generated")},
        "released": " ".join(str(1 + int((round(t, 5) - 3160) // p)) for t, *_ in g),
        "decode_ns": " ".join(
            str(round(d[j] * 1e6)) if j in d else "-1" for j in range(len(g))
        ),
        "source": " ".join(map(str, ids)),
    }


def run(phase, solve_now=False, write=False):
    by_arm = {(key(x), x["arm"]): x for x in matched(phase)}
    clocks = [clock(x, by_arm[key(x), "loss"]) for x in read(phase + "_clocks")]
    name = phase + "_bound"
    if solve_now:
        rows = []
        for c in clocks:
            out, order = solve(c)
            assert out["protected_feasible"] == out["protected_upper"], key(c)
            rows.append(dict(**out, protected_order=order))
        export(name, rows, True)
    results = read(name)
    for c, x in zip(clocks, results, strict=True):
        k = key(c)
        assert k == key(x)
        ref = by_arm[k, "capacity"]
        assert x["eligible"] == ref["eligible"] and int(
            x["decoded_blocks"]
        ) * 600 == int(ref["decoded"])
        actual, cap = score(c, c["source"])
        best, delay = score(c, x["protected_order"])
        assert actual == int(ref["ontime"]) == int(x["actual"])
        assert abs(cap / 1e6 - float(ref["p95_ms"])) <= 0.000501
        assert round(cap / 1e6, 3) == float(x["p95_ms"])
        assert delay <= cap and round(delay / 1e6, 3) == float(x["protected_p95_ms"])
        assert (
            actual
            <= best
            == int(x["protected_feasible"])
            == int(x["protected_upper"])
            <= int(x["bounded"])
        )
        assert (
            actual
            <= int(x["same_ids"])
            <= int(x["bounded"])
            <= int(x["relaxed"])
            <= min(int(x["eligible"]), int(x["decoded_blocks"]))
        )
    summary = []
    for p in ("150", "200"):
        for scene in ["all"] + sorted({x["case"] for x in results}):
            a = [
                x
                for x in results
                if x["period_ms"] == p and scene in ("all", x["case"])
            ]
            summary.append(
                {
                    "period_ms": p,
                    "case": scene,
                    "n": len(a),
                    "actual_pct": round(
                        mean(100 * int(x["actual"]) / int(x["eligible"]) for x in a), 5
                    ),
                    "oracle_pct": round(
                        mean(
                            100 * int(x["protected_upper"]) / int(x["eligible"])
                            for x in a
                        ),
                        5,
                    ),
                    "extra_blocks": sum(
                        int(x["protected_upper"]) - int(x["actual"]) for x in a
                    ),
                }
            )
    export(phase + "_room", summary, write)
    print(phase, "verified offline schedules", len(clocks))


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        run(phase, "--solve" in sys.argv, "--write" in sys.argv)
