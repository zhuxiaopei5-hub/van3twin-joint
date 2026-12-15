"""Perfect-information diagnostic on the invariant horizon/slots radio clocks."""

import sys
from statistics import mean

from check_bounds import score
from queue_bound import solve
from records import unpack
from replay_mpc import order
from verify_due import key
from verify_mpc import export, matched, read


def clock(raw, r):
    g, d = unpack(raw, r)
    ids = order(g, int(r["period_ms"]), "horizon")
    return {
        **{f: r[f] for f in ("case", "period_ms", "run", "eligible", "generated")},
        "released": " ".join(
            str(1 + int((round(t, 5) - 3160) // int(r["period_ms"]))) for t, *_ in g
        ),
        "decode_ns": " ".join(
            str(round(d[j] * 1e6)) if j in d else "-1" for j in range(len(g))
        ),
        "source": " ".join(map(str, ids)),
    }


def run(compute, write):
    paired = {(key(r), r["arm"]): r for r in matched("focus")}
    clocks = [
        clock(x, paired[key(x), "horizon"])
        for x in read("focus_events")
        if x["arm"] == "horizon"
    ]
    assert len(clocks) == len({key(c) for c in clocks}) == 20
    if compute:
        certs = []
        for c in clocks:
            values, witness = solve(c)
            assert values["protected_feasible"] == values["protected_upper"]
            certs.append({**values, "protected_order": witness})
        export("focus_bound", certs, True)
    data = []
    for c, x in zip(clocks, read("focus_bound"), strict=True):
        k = key(c)
        assert k == key(x)
        r = paired[k, "horizon"]
        a = paired[k, "slots"]
        actual, cap = score(c, c["source"])
        best, delay = score(c, x["protected_order"])
        assert actual == int(r["ontime"]) == int(x["actual"])
        assert abs(cap / 1e6 - float(r["p95_ms"])) <= 0.000501
        assert round(cap / 1e6, 3) == float(x["p95_ms"])
        assert (
            best == int(x["protected_feasible"]) == int(x["protected_upper"]) >= actual
        )
        assert delay <= cap and round(delay / 1e6, 3) == float(x["protected_p95_ms"])
        assert int(x["bounded"]) >= max(best, int(a["ontime"]))
        assert x["eligible"] == r["eligible"]
        data.append((r, a, best))
    out = []
    for p in ("150", "200"):
        for case in ["all"] + sorted({r["case"] for r, _, _ in data}):
            sample = [
                (r, a, b)
                for r, a, b in data
                if r["period_ms"] == p and case in ("all", r["case"])
            ]
            out.append(
                {
                    "case": case,
                    "period_ms": p,
                    "horizon_pct": round(
                        mean(float(r["ontime_pct"]) for r, _, _ in sample), 6
                    ),
                    "slots_pct": round(
                        mean(float(a["ontime_pct"]) for _, a, _ in sample), 6
                    ),
                    "protected_pct": round(
                        mean(100 * b / int(r["eligible"]) for r, _, b in sample), 6
                    ),
                    "extra_over_horizon": sum(
                        b - int(r["ontime"]) for r, _, b in sample
                    ),
                    "at_least_slots": sum(b >= int(a["ontime"]) for _, a, b in sample),
                    "runs": len(sample),
                }
            )
    export("focus_room", out, write)
    print("Checked 20 P95-constrained schedules on horizon clocks")


if __name__ == "__main__":
    run("--solve" in sys.argv, "--write" in sys.argv)
