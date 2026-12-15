"""Count on-time transitions by generation time, not by the later service time."""

import sys
from collections import Counter

from trace_audit import directory, table
from verify_age import export, key, matched, read


def successes(r):
    d = directory(r)
    period = int(r["period_ms"])
    ok = set()
    for x in table(d / "packets.csv"):
        if x["event"] != "DECODE_DONE":
            continue
        src = int(x["bitmap"]) - 2
        assert 0 <= src < int(r["generated"]) // 600
        if (
            src < int(r["eligible"])
            and float(x["time_s"]) * 1000 <= 4160 + period * src
        ):
            ok.add(src)
    assert len(ok) == int(r["ontime"])
    return ok


def build():
    rows = matched("routes")
    ref = {key(r): successes(r) for r in rows if r["arm"] == "due"}
    totals = Counter()
    for r in rows:
        if r["arm"] != "age":
            continue
        scene, p, _ = key(r)
        a, b = ref[key(r)], successes(r)
        for i in range(int(r["eligible"])):
            t = (3160 + i * int(p)) // 5000 * 5
            event = (
                "both"
                if i in a and i in b
                else "rescued"
                if i in b
                else "displaced"
                if i in a
                else "neither"
            )
            totals[(scene, p, t, event)] += 1
    output = []
    for scene, p, t in sorted({(scene, p, t) for scene, p, t, event in totals}):
        row = {"scene": scene, "period_ms": p, "from_s": t, "until_s": t + 5}
        row.update(
            {
                k: totals[scene, p, t, k]
                for k in ("both", "rescued", "displaced", "neither")
            }
        )
        output.append({**row, "net": row["rescued"] - row["displaced"]})
    export("generation", output, True)


def check():
    cohorts = read("generation")
    seen = set()
    for r in cohorts:
        k = r["scene"], r["period_ms"], r["from_s"]
        assert k not in seen
        seen.add(k)
        assert int(r["until_s"]) - int(r["from_s"]) == 5
        assert int(r["net"]) == int(r["rescued"]) - int(r["displaced"])
    for r in read("routes_tails"):
        if r["scene"] == "all" or r["arm"] != "age":
            continue
        rows = [
            x
            for x in cohorts
            if (x["scene"], x["period_ms"]) == (r["scene"], r["period_ms"])
        ]
        for k in ("rescued", "displaced"):
            assert sum(int(x[k]) for x in rows) == int(r[k])
        assert sum(int(x["both"]) + int(x["rescued"]) for x in rows) == int(r["ok"])
        assert sum(
            int(x[k]) for x in rows for k in ("both", "rescued", "displaced", "neither")
        ) == int(r["eligible"])
    print("Generation cohorts reconciled")


if __name__ == "__main__":
    if "--run" in sys.argv:
        build()
    check()
