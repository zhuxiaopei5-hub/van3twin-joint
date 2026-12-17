"""Queue-only ablations on the same grants, with decode times used only for scoring."""

import sys
from math import ceil, inf
from statistics import mean

import window_loss
from replay_loss import FULL, choose, inputs
from trace_audit import directory, table
from verify_due import INVARIANTS, key
from verify_rolling import export, matched, read

MODES = ("loss", "rolling", "blind_loss", "blind_rolling")


def schedule(grants, p, stop, rolling):
    pending, history, order = [], [], []
    released = overrides = 0
    for j, (t, nominal, word, pos, cost) in enumerate(grants):
        count = 1 + int((round(t, 5) - 3160) // p)
        pending.extend(range(released, count))
        released = count
        original, _, risky = choose(
            pending, j, p, stop, t, nominal, word, pos, cost, FULL
        )
        choice = original
        if rolling and j >= 10:
            f = nominal + (340 if risky else 0)
            if p == 200 and (word >> 24 & 7) == 7:
                f -= 150
            head = pending[0]
            age = f - 3160 - head * p
            growth = f - history[j - 10] - 10 * p
            if p == 200 and pos > 0 and growth > 600 and age > 4300:
                choice = head
            if p == 150 and growth > 900 and age <= 8500 and (j + 1 - head) * p <= 3000:
                target = next((i for i in pending if 4160 + i * p >= f), head)
                if f <= min(stop, 4160 + p * target) < f + cost:
                    choice = target
        history.append(nominal)
        assert (j - choice) * p <= 3000
        overrides += int(choice != original)
        pending.remove(choice)
        order.append(choice)
    return order, overrides


def score(ref, live):
    p, n = int(ref["period_ms"]), int(ref["eligible"])
    stop = round(1000 * float(ref["deadline_s"]))
    grants, decoded = inputs(ref)
    for name in MODES:
        blind = name.startswith("blind")
        rolling = name.endswith("rolling")
        order, overrides = schedule(grants, p, inf if blind else stop, rolling)
        delays = sorted(t - 3160 - order[j] * p for j, t in decoded.items())
        ok = {
            order[j]
            for j, t in decoded.items()
            if order[j] < n and t <= 4160 + order[j] * p
        }
        p95 = round(delays[ceil(0.95 * len(delays)) - 1], 3)
        if not blind:
            row = live if rolling else ref
            assert order == [
                int(x["source"]) for x in table(directory(row) / "admission.csv")
            ], key(ref)
            assert len(ok) == int(row["ontime"]) and p95 == float(row["p95_ms"])
        if not rolling:
            baseline = ok
        yield {
            **{k: ref[k] for k in ("case", "period_ms", "run", "binary", "eligible")},
            "arm": name,
            "ontime": len(ok),
            "p95_ms": p95,
            "worst_ms": round(delays[-1], 3),
            "body": sum(4160 + i * p <= stop - 2000 for i in ok),
            "gained": len(ok - baseline),
            "lost": len(baseline - ok),
            "overrides": overrides,
        }


def rate_export(name, rows, write):
    export(name.replace("routes_", "routes_rate_"), rows, write)


def rate_read(name):
    return read("routes_rate_windows" if name == "routes_windows" else name)


def generate(phase):
    rows = matched(phase)
    refs = {key(x): x for x in rows if x["arm"] == "loss"}
    export(
        phase + "_replay",
        [x for r in rows if r["arm"] == "rolling" for x in score(refs[key(r)], r)],
        True,
    )
    window_loss.generate(phase, matched, export, "loss", "rolling")
    if phase == "routes":
        window_loss.generate(phase, matched, rate_export, "loss", "rate")


def verify(phase, write=False):
    window_loss.summarize(phase, write, matched, read, export, "loss", "rolling")
    live = {(key(x), x["arm"]): x for x in matched(phase)}
    if phase == "routes":
        window_loss.summarize(
            phase, write, matched, rate_read, rate_export, "loss", "rate"
        )
        for (k, a), row in live.items():
            if a == "rate":
                assert all(row[f] == live[k, "loss"][f] for f in INVARIANTS)
    audit = {(key(x), x["arm"]): x for x in read(phase + "_audit")}
    windows = {key(x): x for x in read(phase + "_windows") if x["window"] == "body"}
    rows = read(phase + "_replay")
    data = {(key(x), x["arm"]): x for x in rows}
    assert len(data) == len(rows) and set(data) == {
        (k, a) for k in windows for a in MODES
    }
    for (k, a), x in data.items():
        ref = live[k, "loss"]
        old = data[k, a.replace("rolling", "loss")]
        n = int(x["eligible"])
        assert x["binary"] == ref["binary"] and x["eligible"] == ref["eligible"]
        assert 0 <= int(x["body"]) <= int(windows[k]["n"])
        assert 0 <= int(x["ontime"]) - int(x["body"]) <= n - int(windows[k]["n"])
        assert 0 <= int(x["overrides"]) <= int(ref["issued"]) // 600
        assert 0 <= float(x["p95_ms"]) <= float(x["worst_ms"])
        assert 0 <= int(x["gained"]) <= n - int(old["ontime"])
        assert 0 <= int(x["lost"]) <= int(old["ontime"])
        assert int(x["ontime"]) - int(old["ontime"]) == int(x["gained"]) - int(
            x["lost"]
        )
        if a.endswith("loss"):
            assert all(int(x[f]) == 0 for f in ("gained", "lost", "overrides"))
        if not a.startswith("blind"):
            assert x["body"] == windows[k]["old" if a == "loss" else "new"]
            assert x["worst_ms"] == audit[k, a]["worst_ms"]
            assert all(x[f] == live[k, a][f] for f in ("ontime", "p95_ms"))
            assert (
                x["gained"] == audit[k, a]["rescued"]
                and x["lost"] == audit[k, a]["displaced"]
            )
    summary = []
    for p in ("150", "200"):
        for prefix in ("", "blind_"):
            pairs = [
                (data[k, prefix + "loss"], data[k, prefix + "rolling"])
                for k in windows
                if k[1] == p
            ]
            delta = [int(b["ontime"]) - int(a["ontime"]) for a, b in pairs]
            summary.append(
                dict(
                    period_ms=p,
                    arm=prefix + "rolling",
                    n=len(pairs),
                    improved=sum(d > 0 for d in delta),
                    tied=delta.count(0),
                    worse=sum(d < 0 for d in delta),
                    ontime_pp=round(
                        mean(
                            100 * d / int(b["eligible"])
                            for d, (_, b) in zip(delta, pairs, strict=True)
                        ),
                        6,
                    ),
                    p95_ms=round(
                        mean(float(b["p95_ms"]) - float(a["p95_ms"]) for a, b in pairs),
                        6,
                    ),
                    net=sum(delta),
                    body_net=sum(int(b["body"]) - int(a["body"]) for a, b in pairs),
                    **{
                        f: sum(int(b[f]) for a, b in pairs)
                        for f in ("gained", "lost", "overrides")
                    },
                )
            )
    export(phase + "_effects", summary, write)


if __name__ == "__main__":
    for phase in [s for s in sys.argv[1:] if not s.startswith("--")]:
        if "--traces" in sys.argv:
            generate(phase)
        verify(phase, "--write" in sys.argv)
