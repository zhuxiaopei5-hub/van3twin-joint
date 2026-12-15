"""Offline checks and paired accounting for every subset of the three decisions."""

import sys
from statistics import mean

from verify_due import key
from verify_loss import export, matched, read


def summarize(phase, write=False):
    pair = {
        (key(x), x["arm"]): x for x in matched(phase) if x["arm"] in ("loss", "rate")
    }
    stats = {(key(x), x["arm"]): x for x in read(phase + "_audit")}
    replay = read(phase + "_replay")
    expected = {(k, b) for k, a in pair if a == "rate" for b in range(8)}
    for r in replay:
        k = key(r)
        b = int(r["flags"])
        expected.remove((k, b))
        ref = pair[k, "rate"]
        assert r["eligible"] == ref["eligible"] and r["binary"] == ref["binary"]
        assert int(r["ontime"]) == int(ref["ontime"]) + int(r["rescued"]) - int(
            r["displaced"]
        )
        assert (
            0 <= int(r["rescue_ok"]) <= int(r["attempted"]) <= int(ref["issued"]) // 600
        )
        assert 0 <= int(r["last2s_ok"]) <= int(r["ontime"]) <= int(r["eligible"])
        assert round(100 * int(r["ontime"]) / int(r["eligible"]), 6) == float(
            r["ontime_pct"]
        )
        assert 0 < float(r["p95_ms"]) <= float(r["worst_ms"])
        if b in (0, 7):
            arm = "rate" if b == 0 else "loss"
            for f in ("ontime", "p95_ms", "unissued_eligible"):
                assert r[f] == pair[k, arm][f]
            for f in ("rescued", "displaced", "worst_ms"):
                assert r[f] == stats[k, arm][f]
        if b == 0:
            assert int(r["changed"]) == 0
        if not b & 4 or k[1] == "200":
            assert int(r["attempted"]) == 0
        if not b & 2 or k[1] == "200":
            assert int(r["protected"]) == 0
    assert not expected
    rows = []
    for p in ("150", "200"):
        for b in range(8):
            subset = [r for r in replay if r["period_ms"] == p and int(r["flags"]) == b]
            avg = {
                f: round(mean(float(x[f]) for x in subset), 6)
                for f in ("ontime_pct", "p95_ms", "worst_ms", "unissued_eligible")
            }
            sums = {
                f: sum(int(x[f]) for x in subset)
                for f in (
                    "ontime",
                    "rescued",
                    "displaced",
                    "protected",
                    "attempted",
                    "rescue_ok",
                    "last2s_ok",
                )
            }
            rows.append(dict(period_ms=p, flags=b, n=len(subset), **avg, **sums))
    export(phase + "_ablation", rows, write)


if __name__ == "__main__":
    for name in [s for s in sys.argv[1:] if not s.startswith("--")]:
        summarize(name, "--write" in sys.argv)
