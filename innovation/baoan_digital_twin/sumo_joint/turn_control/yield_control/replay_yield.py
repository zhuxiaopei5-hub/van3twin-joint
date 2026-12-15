"""Independently replay admissions and issued repair commands from PC5 words."""

import sys
from collections import Counter, defaultdict
from math import ceil

from horizon.policy import Horizon
from records import check_order, clocks_for, unpack
from replay_capacity import metrics
from trace_audit import directory, table
from verify_due import key
from verify_yield import FULL, export, matched, read
from yield_policy import AgeQueue

ARMS = ("horizon", "queue", "repair", FULL)
FRAME = 0.243734286969
SETUP = 2 + 2.870555500 + 169.949926


def check_shutdown(grants, raw, stop_ms):
    # Timers may be armed before stop but cannot authorize work at or after it.
    assert all(t < stop_ms for t, *_ in grants)
    assert all(float(x.split(":", 1)[0]) * 1000 < stop_ms for x in raw.split())


def events(row):
    d = directory(row)
    reports = {}
    grants = defaultdict(list)
    for x in table(d / "packets.csv"):
        seq = x["seq"]
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[seq] = (x["time_s"], int(x["target"]) & 7, x["chunk"], x["bitmap"])
        if x["event"] == "WIRE_TX" and x["kind"] == "8":
            t, site, _, _ = reports[seq]
            assert t == x["time_s"] and int(x["target"]) == site
            grants[seq].append(str(int(x["chunk"]) // 600) + "-" + x["bitmap"])
    return " ".join(
        ":".join(map(str, (*reports[s], s, ",".join(g)))) for s, g in grants.items()
    )


def order(g, p, arm, rev):
    policy = AgeQueue(p, rev) if arm in ("queue", FULL) else Horizon(p, 2)
    waiting = []
    previous = 0
    ids = []
    for j, (t, nom, w, k, _) in enumerate(g):
        n = 1 + int((round(t, 5) - 3160) // p)
        assert n >= previous and n > j
        waiting.extend(range(previous, n))
        previous = n
        i = policy.choose(t, nom, w, k, waiting)
        waiting.remove(i)
        assert (j - i) * p <= 3000 and (not waiting or (j + 1 - waiting[0]) * p <= 3000)
        ids.append(i)
    return ids


def price(miss, ask, slack, used, rate, rev):
    if slack >= 0 and used + miss <= 320:
        return min(ask, miss + int(slack / FRAME))
    if rev == 5:
        if rate == 0:
            return min(ask, 64)
        if rate < 0:
            return min(ask, miss + 32)
        return min(ask, ceil(1.1 * miss / max(0.24, rate)) + 2)
    if rev == 4:
        if rate == 0:
            return min(ask, 64)
        if miss <= 96 or rate > 0:
            return ask
        return min(ask, miss + 32)
    if 0 <= rate < 0.08:
        return min(ask, 64)
    if rate < 0:
        return min(ask, miss + min(32, (miss + 1) // 2))
    return min(ask, ceil(miss / max(0.4, rate)) + 2)


def commands(raw, ids, g, d, r):
    rev = int(r["revision"])
    p = int(r["period_ms"])
    active = r["arm"] in ("repair", FULL)
    prev = {}
    tally = Counter()
    affected = set()
    stamp = 0
    for item in raw["reports"].split():
        t, site, last, w, s, wire = item.split(":")
        t = float(t) * 1000
        assert t > stamp
        stamp = t
        site, last, w, s = map(int, (site, last, w, s))
        requests = [((s >> 3) & 1023, last & 511)]
        for i in (0, 1):
            m = (last >> (9 + 10 * i)) & 1023
            j = (w >> (9 * i)) & 511
            if m and j < len(g) and g[j][0] < t:
                requests.append((m, j))

        def slack(m, j, used=0, t=t):
            return 4160 + p * ids[j] - t - SETUP - (used + m) * FRAME

        requests.sort()
        if active:
            requests.sort(key=lambda a: not (a[0] <= 320 and slack(*a) >= 0))
        used = 0
        plan = []
        for m, j in requests:
            if used >= 320:
                break
            assert 0 < m <= 600 and g[j][0] <= t
            margin = slack(m, j, used)
            ask = m
            if w & (1 << 27):
                ask = 5 * m + 8
            elif w & (1 << 28) and m <= 96:
                ask = m + min(32, 3 + (m + 1) // 2)
            rate = -1
            if j in prev:
                when, station, missing, sent = prev[j]
                if site == station and t - when <= 600:
                    rate = max(0, min(1, (missing - m) / sent))
            want = (
                price(m, ask, margin, used, rate, rev)
                if active and not w & (1 << 21)
                else ask
            )
            take = min(320 - used, want)
            tally["cut"] += min(320 - used, ask) - take
            tally["possible" if margin >= 0 and used + m <= 320 else "other"] += take
            if rate == 0:
                tally["stalled"] += take
            if w & (1 << 27):
                tally["severe"] += take
            prev[j] = t, site, m, take
            plan.append(f"{j}-{take}")
            affected.add(j)
            used += take
        assert ",".join(plan) == wire, (key(r), r["arm"], item, plan)
        tally["frames"] += used
        tally["batches"] += 1
    assert tally["frames"] == int(r["repair_frames"])
    ontime = sum(
        j in d and ids[j] < int(r["eligible"]) and d[j] <= 4160 + p * ids[j]
        for j in affected
    )
    return dict(
        **{
            k: tally[k]
            for k in (
                "frames",
                "batches",
                "severe",
                "cut",
                "stalled",
                "possible",
                "other",
            )
        },
        blocks=len(affected),
        ontime_repaired=ontime,
    )


def verify(phase, write=False, traces=False):
    rows = matched(phase)
    name = phase + "_events"
    ref = {(key(r), r["arm"]): r for r in rows if r["arm"] in ARMS}
    if traces:
        out = []
        for arm in ARMS:
            for row in clocks_for(rows, arm):
                out.append(dict(**row, arm=arm, reports=events(ref[key(row), arm])))
        export(name, out, True)
    results = []
    for raw in read(name):
        r = ref.pop((key(raw), raw["arm"]))
        g, d = unpack(raw, r)
        p = int(r["period_ms"])
        ids = order(g, p, r["arm"], int(r["revision"]))
        check_order(raw, ids, r)
        ok, tail = metrics(ids, d, p, int(r["eligible"]))
        assert ok == int(r["ontime"]) and tail == float(r["p95_ms"])
        stats = commands(raw, ids, g, d, r)
        stop = round(float(r["deadline_s"]) * 1000)
        check_shutdown(g, raw["reports"], stop)
        last = sum(
            ids[j] < int(r["eligible"])
            and t <= 4160 + p * ids[j]
            and 4160 + p * ids[j] > stop - 5000
            for j, t in d.items()
        )
        results.append(
            dict(
                case=r["case"],
                period_ms=p,
                run=r["run"],
                arm=r["arm"],
                ontime=ok,
                p95_ms=tail,
                last5=last,
                **stats,
            )
        )
    assert not ref
    export(phase + "_repairs", results, write)
    print(
        phase,
        len(results),
        "exact orders and",
        sum(x["batches"] for x in results),
        "repair batches",
    )


if __name__ == "__main__":
    verify(sys.argv[1], "--write" in sys.argv, "--traces" in sys.argv)
