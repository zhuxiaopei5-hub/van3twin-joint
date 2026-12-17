"""Per-run queue and switching attribution; use the same held-out link for both forecasts."""

from collections import Counter
from math import ceil
from statistics import mean

from trace_audit import directory, table
from verify_conf import export, matched
from verify_rate import matched as earlier


def forecast(d):
    samples = [
        list(map(float, t.split())) for t in (d / "common.txt").read_text().splitlines()
    ]
    state = {}
    emitted = []
    for j, row in enumerate(samples):
        now = row[0]
        for n in range(2, 7):
            stamp, db = row[2 * n - 2 : 2 * n]
            assert stamp <= now
            last, prev, slope = state.get(n, (-100, -300, 0))
            if last >= stamp:
                continue
            delta = max(-2, min(2, db - prev)) if stamp - last < 0.25 else 0.0
            state[n] = (stamp, db, delta)
            old = db + 3 * max(-0.8, min(0.3, delta))
            value = db
            if delta * slope > 0:
                value += 1.5 * max(-0.8, min(0.3, (delta + slope) / 2))
            if now - stamp <= 0.15:
                emitted.append((j, n, db, old, value))
    # Score the fixed predictions only on later measurements of the same link.
    errors = []
    for j, n, db, old, value in emitted:
        if j + 3 >= len(samples):
            continue
        future = samples[j + 3]
        stamp, observed = future[2 * n - 2 : 2 * n]
        if future[0] - stamp <= 0.1:
            errors.append([abs(v - observed) for v in (db, old, value)])
    return dict(
        predicted=len(emitted),
        measured=len(errors),
        **{
            k: round(sum(v), 6)
            for k, v in zip(
                ("hold_abs", "rate_abs", "conf_abs"), zip(*errors), strict=True
            )
        },
    )


def detail(r):
    d = directory(r)
    admit = table(d / "admission.csv")
    stats = []
    sites = []
    repairs = Counter()
    groups = []
    for x in table(d / "packets.csv"):
        t = float(x["time_s"])
        i = int(x["chunk"]) // 600
        if x["event"] == "WIRE_TX" and int(x["target"]):
            n = x["target"]
            if not sites or sites[-1][1] != n:
                sites.append((t, n))
            size = int(x["bitmap"])
            if x["kind"] == "5":
                assert len(groups) == i
                groups.extend([(t, j) for j in range(size // 600)])
            else:
                repairs[i] += size
        if x["event"] == "DECODE_DONE" and t <= float(r["deadline_s"]):
            j = int(admit[i]["source"])
            origin = 3.16 + j * int(r["period_ms"]) / 1000
            issue = float(admit[i]["time_s"])
            stats.append(
                (
                    (t - origin) * 1000,
                    (issue - origin) * 1000,
                    (t - issue) * 1000,
                    (i - j) * int(r["period_ms"]),
                )
            )
    assert len(sites) == int(r["switches"]) + 1 and sum(repairs.values()) == int(
        r["repair_tx"]
    )
    tail = sorted(stats)[ceil(0.95 * len(stats)) - 1 :]
    assert abs(tail[0][0] - float(r["p95_ms"])) <= 0.00051
    returns = [
        (b[0], b[1], c[0] - b[0])
        for a, b, c in zip(sites, sites[1:], sites[2:])
        if a[1] == c[1] and c[0] - b[0] < 1.0
    ]
    return {
        **{k: r[k] for k in ("binary", "case", "run", "period_ms", "arm")},
        "short_returns": len(returns),
        "via": " ".join(f"{site}@{t:.3f}/{stay:.3f}" for t, site, stay in returns),
        "later_repairs": sum(c for i, c in repairs.items() if groups[i][1] > 0),
        "tail_n": len(tail),
        **{
            k: round(mean(z), 6)
            for k, z in zip(
                ("tail_ms", "wait_ms", "service_ms", "shift_ms"),
                zip(*tail),
                strict=True,
            )
        },
    }


def run(phase):
    runs = earlier("routes") if phase == "prior" else matched(phase)
    arms = ("age", "rate") if phase == "prior" else ("rate", "conf")
    export(phase + "_detail", [detail(r) for r in runs if r["arm"] in arms], True)
    if phase != "prior":
        from queue_replay import run as replay

        replay(phase)
        export(
            phase + "_accuracy",
            [
                {
                    **{
                        k: r[k]
                        for k in ("case", "period_ms", "run", "binary", "observations")
                    },
                    **forecast(directory(r)),
                }
                for r in runs
                if r["arm"] == "rate"
            ],
            True,
        )


if __name__ == "__main__":
    import sys

    run(sys.argv[1])
