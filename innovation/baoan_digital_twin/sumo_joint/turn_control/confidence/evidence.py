"""Offline checks of per-run tails, fixed-link prediction errors and switching."""

import sys
from statistics import mean

from verify_conf import export, matched, read
from verify_due import key
from verify_rate import matched as previous


def summary(phase, write=False):
    rows = previous("routes") if phase == "prior" else matched(phase)
    arms = ["age", "rate"] if phase == "prior" else ["rate", "conf"]
    if phase == "routes":
        fifo = {
            (key(r), r["arm"]): r
            for r in rows
            if r["period_ms"] == "150" and r["arm"] in ("control", "rssi", "dist")
        }
        for x in read("routes_fifo"):
            r = fifo.pop((key(x), x["arm"]))
            assert r["binary"] == x["binary"]
            ids = list(map(int, x["on_time_ids"].split()))
            assert len(ids) == int(r["ontime"]) and ids == sorted(set(ids))
            assert all(0 <= i < int(r["eligible"]) for i in ids)
        assert not fifo
    ref = {(key(r), r["arm"]): r for r in rows if r["arm"] in arms}
    detail = read(phase + "_detail")
    todo = set(ref)
    for a in detail:
        idx = key(a), a["arm"]
        todo.remove(idx)
        r = ref[idx]
        assert a["binary"] == r["binary"]
        assert 0 <= int(a["later_repairs"]) <= int(r["repair_tx"])
        assert len(a["via"].split()) == int(a["short_returns"]) <= int(r["switches"])
        assert (
            abs(float(a["tail_ms"]) - float(a["wait_ms"]) - float(a["service_ms"]))
            < 0.00001
        )
        assert float(a["tail_ms"]) + 0.001 >= float(r["p95_ms"])
    assert not todo
    if phase == "prior":
        return
    todo = {key(r) for r in rows if r["arm"] == "rate"}
    acc = read(phase + "_accuracy")
    for a in acc:
        todo.remove(key(a))
        r = ref[key(a), "rate"]
        assert a["observations"] == r["observations"] and a["binary"] == r["binary"]
        assert 0 < int(a["measured"]) <= int(a["predicted"]) <= 5 * int(r["decisions"])
    assert not todo
    todo = {(k, q) for k in ref for q in range(3)}
    for a in read(phase + "_forecast"):
        idx = key(a), a["arm"]
        todo.remove((idx, int(a["quality"])))
        assert ref[idx]["binary"] == a["binary"]
        assert (
            0
            <= int(a["weak"])
            <= int(a["observed"])
            <= int(a["reports"])
            <= int(ref[idx]["decisions"])
        )
    assert not todo
    replay = read(phase + "_replay")
    todo = {(idx, policy) for idx in ref for policy in arms}
    for x in replay:
        idx = key(x), x["arm"]
        todo.remove((idx, x["queue"]))
        r = ref[idx]
        assert x["binary"] == r["binary"] and x["eligible"] == r["eligible"]
        assert 0 <= int(x["changed"]) <= int(r["issued"]) // 600
        assert 0 <= int(x["ontime"]) <= int(x["eligible"])
        assert round(100 * int(x["ontime"]) / int(x["eligible"]), 6) == float(
            x["ontime_pct"]
        )
        assert float(x["p95_ms"]) > 0
        if x["arm"] == x["queue"]:
            assert (
                int(x["changed"]) == 0
                and x["ontime"] == r["ontime"]
                and float(x["p95_ms"]) == float(r["p95_ms"])
            )
    assert not todo
    out = []
    for scene in sorted({x["case"] for x in acc}) + ["all"]:
        for period in ("150", "200"):

            def group(x, s=scene, p=period):
                return x["period_ms"] == p and s in (x["case"], "all")

            g = list(filter(group, acc))
            n = sum(int(x["measured"]) for x in g)
            entry = dict(
                scene=scene,
                period_ms=period,
                n=n,
                **{
                    k + "_mae": round(sum(float(x[k + "_abs"]) for x in g) / n, 6)
                    for k in ("hold", "rate", "conf")
                },
            )
            for arm in arms:
                items = [x for x in detail if group(x) and x["arm"] == arm]
                entry[arm + "_returns"] = sum(int(x["short_returns"]) for x in items)
                for k in (
                    "later_repairs",
                    "tail_ms",
                    "wait_ms",
                    "service_ms",
                    "shift_ms",
                ):
                    entry[arm + "_" + k] = round(mean(float(x[k]) for x in items), 6)
                for policy in arms:
                    subset = [
                        x
                        for x in replay
                        if group(x) and x["arm"] == arm and x["queue"] == policy
                    ]
                    for metric in ("ontime_pct", "p95_ms"):
                        entry[arm + "_" + policy + "_" + metric] = round(
                            mean(float(x[metric]) for x in subset), 6
                        )
            out.append(entry)
    export(phase + "_diagnosis", out, write)


if __name__ == "__main__":
    for phase in ["prior", *[a for a in sys.argv[1:] if not a.startswith("--")]]:
        summary(phase, "--write" in sys.argv)
