"""Split eligible sources by their individual deadline, including never issued blocks."""

import sys
from statistics import mean

from replay_due import positions
from trace_audit import directory, table
from verify_due import key
from verify_loss import export, matched, read


def blocks(row):
    ids = [int(a["source"]) for a in table(directory(row) / "admission.csv")]
    _, times = positions(row)
    return {ids[j]: t for j, t in times.items()}


def generate(phase, matched=matched, export=export, baseline="rate", candidate="loss"):
    refs = {key(x): x for x in matched(phase) if x["arm"] == baseline}
    out = []
    for row in matched(phase):
        if row["arm"] != candidate:
            continue
        p = int(row["period_ms"])
        eligible = int(row["eligible"])
        stop = round(1000 * float(row["deadline_s"]))
        rate = blocks(refs[key(row)])
        loss = blocks(row)
        for window in ("body", "last"):
            ids = {
                i
                for i in range(eligible)
                if (4160 + i * p > stop - 2000) == (window == "last")
            }
            old = {i for i in ids if rate.get(i, float("inf")) <= 4160 + i * p}
            new = {i for i in ids if loss.get(i, float("inf")) <= 4160 + i * p}
            out.append(
                {
                    **{k: row[k] for k in ("case", "run", "period_ms", "binary")},
                    "window": window,
                    "n": len(ids),
                    "old": len(old),
                    "new": len(new),
                    "gained": len(new - old),
                    "lost": len(old - new),
                    "old_decoded": len(ids.intersection(rate)),
                    "new_decoded": len(ids.intersection(loss)),
                    "gain_ids": " ".join(map(str, sorted(new - old))),
                    "loss_ids": " ".join(map(str, sorted(old - new))),
                }
            )
    export(phase + "_windows", out, True)


def summarize(
    phase,
    write=False,
    matched=matched,
    read=read,
    export=export,
    baseline="rate",
    candidate="loss",
):
    pairs = {key(x): x for x in matched(phase) if x["arm"] == candidate}
    old = {key(x): x for x in matched(phase) if x["arm"] == baseline}
    audit = {key(x): x for x in read(phase + "_audit") if x["arm"] == candidate}
    rows = read(phase + "_windows")
    assert len(rows) == 2 * len(pairs)
    for k, r in pairs.items():
        subset = [x for x in rows if key(x) == k]
        assert {x["window"] for x in subset} == {"body", "last"}
        for x in subset:
            assert x["binary"] == r["binary"]
            ids = {
                i
                for i in range(int(r["eligible"]))
                if (4160 + i * int(k[1]) > round(1000 * float(r["deadline_s"])) - 2000)
                == (x["window"] == "last")
            }
            assert len(ids) == int(x["n"])
            a = set(map(int, x["gain_ids"].split()))
            b = set(map(int, x["loss_ids"].split()))
            assert len(a) == int(x["gained"]) and len(b) == int(x["lost"])
            assert not a.intersection(b) and a.union(b) <= ids
            assert int(x["new"]) - int(x["old"]) == len(a) - len(b)
            for arm in ("old", "new"):
                assert 0 <= int(x[arm]) <= int(x[arm + "_decoded"]) <= len(ids)
        for field, value in [
            ("old", old[k]["ontime"]),
            ("new", r["ontime"]),
            ("gained", audit[k]["rescued"]),
            ("lost", audit[k]["displaced"]),
        ]:
            assert sum(int(x[field]) for x in subset) == int(value)
    # Leave out one route or one simulation run number at a time. Descriptive,
    # not an assumption that packets on a shared route are independent.
    out = []
    for p in ("150", "200"):
        keys = [k for k in pairs if k[1] == p]
        for axis, idx in (("case", 0), ("run", 2)):
            for skip in sorted({k[idx] for k in keys}):
                kept = [k for k in keys if k[idx] != skip]
                change = {
                    f: round(
                        mean(float(pairs[k][f]) - float(old[k][f]) for k in kept), 6
                    )
                    for f in ("ontime_pct", "p95_ms")
                }
                out.append(
                    dict(period_ms=p, exclude=axis, omitted=skip, n=len(kept), **change)
                )
    export(phase + "_sensitivity", out, write)


if __name__ == "__main__":
    for name in [s for s in sys.argv[1:] if not s.startswith("--")]:
        if "--traces" in sys.argv:
            generate(name)
        summarize(name, "--write" in sys.argv)
