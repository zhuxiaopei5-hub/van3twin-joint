"""Recompute paired metrics and validate every stored schedule without simulator access."""

import csv
import math
import sys
from statistics import mean

from run_oracle import ID, OPTIONS, OUT, baseline, save


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def key(r):
    return tuple(r[k] for k in ID)


def index(name, keys, extra=None):
    rows = read(name)
    data = {(key(r) if not extra else (*key(r), r[extra])): r for r in rows}
    assert len(data) == len(rows) and set(data) == keys, name
    return data


def score(clock, order):
    order = [int(i) for i in order.split()]
    release = list(map(int, clock["released"].split()))
    times = list(map(int, clock["decode_ns"].split()))
    p = int(clock["period_ms"])
    m = len(order)
    n = int(clock["generated"]) // 600
    assert m == len(set(order)) == len(release) == len(times)
    assert all(
        0 <= i < r <= n and (j - i) * p <= 3000
        for j, (i, r) in enumerate(zip(order, release))
    )
    assert all((m - i) * p <= 3000 for i in set(range(n)) - set(order))
    delays = []
    ok = 0
    for i, t in zip(order, times):
        if t < 0:
            continue
        delay = t - (3160 + p * i) * 1000000
        assert delay >= 0
        delays.append(delay)
        ok += int(i < int(clock["eligible"]) and delay <= 10**9)
    return ok, sorted(delays)[math.ceil(0.95 * len(delays)) - 1]


def validate_queue(ref):
    clocks = index("clocks", set(ref))
    bounds = index("queue", set(ref))
    plan = index("witness", set(ref))
    policies = ("loss", "timing", "greedy", "both")
    timing = index("timing", {(*k, a) for k in ref for a in policies}, "policy")
    for k, r in ref.items():
        c = clocks[k]
        q = bounds[k]
        assert all(c[f] == r[f] for f in ("generated", "eligible", "packet_sha256"))
        actual, cap = score(c, c["source"])
        assert (
            actual == int(r["ontime"]) == int(q["actual"])
            and q["eligible"] == r["eligible"]
        )
        assert abs(cap / 1e6 - float(r["p95_ms"])) < 0.000501
        ok, delay = score(c, plan[k]["protected_order"])
        assert delay <= cap and round(delay / 1e6, 3) == float(q["protected_p95_ms"])
        assert (
            actual
            <= ok
            == int(q["protected_feasible"])
            == int(q["protected_upper"])
            <= int(q["bounded"])
        )
        assert (
            actual
            <= int(q["same_ids"])
            <= int(q["bounded"])
            <= int(q["relaxed"])
            <= min(int(r["eligible"]), int(r["decoded"]) // 600)
        )
        for a in policies:
            x = timing[*k, a]
            success, tail = score(c, x["order"])
            assert success == int(x["ontime"]) <= int(q["bounded"])
            assert abs(tail / 1e6 - float(x["p95_ms"])) < 0.000501
            if a == "loss":
                assert x["order"] == c["source"]
            if tail <= cap:
                assert success <= ok
    return bounds, timing


def validate_radio(ref):
    radio = index("radio", {(*k, a) for k in ref for a in OPTIONS}, "arm")
    resources = index(
        "resource",
        {(*k, "bytes") for k in ref}
        | {
            (s, p, r, "load" + p)
            for s, t, r in ref
            if t == "150"
            for p in ("160", "180")
        },
        "arm",
    )
    mirrors = index(
        "mirror", {k for k in ref if k[0] in ("R4", "R5_dual") and k[2] == "621"}
    )
    diagnostics = index(
        "decisions", {(*k, a) for k in ref for a in ("power", "look", "loss")}, "arm"
    )
    for k, x in diagnostics.items():
        v = radio[k]
        assert x["packet_hash"] == v["packet_hash"]
        assert (
            0
            <= int(x["single"])
            <= int(x["grants"])
            <= int(x["issued_blocks"])
            == int(v["issued"]) // 600
        )
        assert int(v["sent_bytes"]) == 2208 * (
            610 * int(x["issued_blocks"]) + int(x["extra_fec"]) + int(v["repair_tx"])
        )
        assert 0 <= int(x["fast"]) + int(x["slow"]) <= int(x["reports"])
    sites = index("sites", set(ref))
    exe = {r["binary"] for r in mirrors.values()}
    assert len(exe) == 1
    for k, x in sites.items():
        assert int(x["weak"]) == sum(
            int(x[f]) for f in ("avoidable", "hidden", "all_weak")
        )
        assert int(x["ticks"]) == int(ref[k]["decisions"])
        assert 0 < int(x["forecast_n"]) <= int(x["ticks"])
    for x in [*mirrors.values(), *radio.values(), *resources.values()]:
        s, p, seed = key(x)
        a = x["arm"]
        r = ref[s, "150" if a.startswith("load") else p, seed]
        assert all(
            x[f] == r[f]
            for f in (
                "channel",
                "observations",
                "probes",
                "pc5_tx",
                "deadline_s",
                "poll_budget",
            )
        )
        assert (
            int(x["limit_bytes"])
            == int(r["limit_bytes"]) * (5 if a == "bytes" else 4) // 4
        )
        assert 0 < int(x["sent_bytes"]) <= int(x["limit_bytes"])
        assert x["binary"] in exe or a == "loss" and x["binary"] == r["binary"]
        length = round(float(x["deadline_s"]) * 1000) - 3160
        n = 1 + (length - 1000) // int(p)
        assert (
            int(x["generated"]) == 600 * math.ceil(length / int(p))
            and int(x["eligible"]) == n
        )
        assert 0 < int(x["decoded"]) <= int(x["issued"]) <= int(x["generated"])
        assert int(x["ontime"]) <= min(n, int(x["decoded"]) // 600)
        assert abs(100 * int(x["ontime"]) / n - float(x["ontime_pct"])) <= 1e-6
        assert (
            abs(
                int(x["decoded"]) * 2176 * 8 / (1000 * length)
                - float(x["goodput_mbps"])
            )
            < 1e-6
        )
        if a == "loss":
            assert (
                x["packet_hash"] == r["packet_sha256"]
                and x["action_hash"] == r["actions"]
            )
            for f in (
                "ontime",
                "issued",
                "decoded",
                "sent_bytes",
                "repair_tx",
                "switches",
                "p95_ms",
                "max_gap_s",
            ):
                assert abs(float(x[f]) - float(r[f])) < 1.1e-6
    return radio, resources


def summary(ref):
    bounds, timing = validate_queue(ref)
    radio, resources = validate_radio(ref)
    out = []
    queue = []
    scenes = sorted({k[0] for k in ref})
    for scene in ["all", *scenes]:
        for p in ["150", "200"]:
            keys = [k for k in ref if k[1] == p and scene in ("all", k[0])]
            info = {"scene": scene, "period_ms": p, "n": len(keys)}

            def pct(f, keys=keys):
                return round(
                    mean(
                        100 * int(bounds[k][f]) / int(ref[k]["eligible"]) for k in keys
                    ),
                    6,
                )

            q = {
                **info,
                **{
                    f: pct(f)
                    for f in (
                        "actual",
                        "same_ids",
                        "bounded",
                        "relaxed",
                        "protected_feasible",
                    )
                },
            }
            q["protected_p95_ms"] = round(
                mean(float(bounds[k]["protected_p95_ms"]) for k in keys), 6
            )
            for a in ("loss", "timing", "greedy", "both"):
                q[a + "_pct"] = round(
                    mean(
                        100 * int(timing[*k, a]["ontime"]) / int(ref[k]["eligible"])
                        for k in keys
                    ),
                    6,
                )
                q[a + "_p95_ms"] = round(
                    mean(float(timing[*k, a]["p95_ms"]) for k in keys), 6
                )
            queue.append(q)
            for a in [*OPTIONS, "bytes"] + (
                ["load160", "load180"] if p == "150" else []
            ):
                source = radio if a in OPTIONS else resources
                actual_p = a[4:] if a.startswith("load") else p
                pairs = [
                    (radio[s, p, seed, "loss"], source[s, actual_p, seed, a])
                    for s, _, seed in keys
                ]

                def timely(x):
                    return (
                        int(x["ontime"])
                        * 600
                        * 2176
                        * 8
                        / (1000 * (round(float(x["deadline_s"]) * 1000) - 3160))
                    )

                fields = (
                    "ontime_pct",
                    "p95_ms",
                    "goodput_mbps",
                    "repair_tx",
                    "switches",
                    "max_gap_s",
                    "sent_bytes",
                )
                delta = [
                    float(x["ontime_pct"]) - float(b["ontime_pct"]) for b, x in pairs
                ]
                out.append(
                    {
                        **info,
                        "arm": a,
                        "actual_period_ms": actual_p,
                        **{
                            f: round(mean(float(x[f]) for b, x in pairs), 6)
                            for f in fields
                        },
                        "timely_mbps": round(mean(timely(x) for b, x in pairs), 6),
                        "delta_pp": round(mean(delta), 6),
                        "improved": sum(d > 0 for d in delta),
                        "tied": delta.count(0),
                        "worse": sum(d < 0 for d in delta),
                        "identical_packets": sum(
                            x["packet_hash"] == b["packet_hash"] for b, x in pairs
                        ),
                    }
                )
    return {"means": out, "queue_means": queue}


def check(write=False):
    ref = {key(r): r for r in baseline()}
    assert len(ref) == 60
    for name, data in summary(ref).items():
        if write:
            save(name, data)
        else:
            assert read(name) == [
                {k: str(v) for k, v in row.items()} for row in data
            ], name
    print(
        "60 fixed-clock pairs, 360 radio records, 120 resource interventions, 4 mirrors verified"
    )


if __name__ == "__main__":
    check("--write" in sys.argv)
