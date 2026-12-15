"""Replay source identities and every issued repair from the received feedback."""

import sys
from bisect import bisect_left
from collections import Counter

from capacity.capacity_model import forecast_clock, predict
from coverage_guard.coding import parity
from design_mpc import FLAGS
from records import check_order, clocks_for, unpack
from replay_capacity import metrics
from replay_yield import FRAME, SETUP, check_shutdown, events, price
from replay_yield import order as old_order
from verify_due import key
from verify_mpc import export, matched, read
from window import Window, select

ARMS = ("horizon", "joint_yield", *FLAGS)


def order(g, p, arm):
    plan = FLAGS.get(arm, 0)
    if not plan & 4:
        return old_order(g, p, "horizon" if arm == "horizon" else "joint_yield", 5)
    policy = Window(p, bool(plan & 8))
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


def continuation(g, ids, t, p, w, s, r, used):
    if used >= 320 or not w & (1 << 21) or not (w >> 18) & 7:
        return 0.0
    serial = bisect_left(g, (t,))
    n = 1 + int((round(t, 5) - 3160) // p)
    waiting = sorted(set(range(n)) - set(ids[:serial]))
    if not waiting:
        return 0.0
    rate = (
        4.0
        if int(r["plan"]) & 8
        else predict(p, w, serial >= 10 and t - g[serial - 10][0] > 2100)
    )
    nom = t + 12 + (used + 602 + parity(r["mode"], s)) * FRAME + 169.949926
    f = forecast_clock(p, nom, w, 0) + (20 if p == 150 else 0)
    return select(p, serial, f, 1000 / rate, waiting, value=True)


def commands(raw, ids, g, d, r):
    p = int(r["period_ms"])
    active = r["arm"] not in ("horizon", "slots")
    # Even the final remaining budget covers the largest mixed first grant.
    assert int(r["limit_bytes"]) - int(r["sent_bytes"]) >= (320 + 666) * 2208
    prev = {}
    tally = Counter()
    stamp = 0
    for item in raw["reports"].split():
        t, site, last, w, s, wire = item.split(":")
        t = float(t) * 1000
        assert stamp < t
        stamp = t
        site, last, w, s = map(int, (site, last, w, s))
        requests = [((s >> 3) & 1023, last & 511)]
        for i in range(2):
            m = (last >> (9 + 10 * i)) & 1023
            j = (w >> (9 * i)) & 511
            if m and j < len(g) and g[j][0] < t:
                requests.append((m, j))

        def margin(j, frames, t=t):
            return 4160 + p * ids[j] - t - SETUP - frames * FRAME

        requests.sort()
        if active:
            requests.sort(key=lambda a: not (a[0] <= 320 and margin(a[1], a[0]) >= 0))
        used = 0
        reward = 0.0
        choices = []
        best = -1e30
        keep = 0
        immediate = -1e30
        short = 0
        bonus = []
        for m, j in requests:
            if used == 320:
                break
            assert 0 < m <= 600 and g[j][0] <= t
            ask = m
            if w & (1 << 27):
                ask = 5 * m + 8
            elif w & (1 << 28) and m <= 96:
                ask += min(32, 3 + (m + 1) // 2)
            rate = -1.0
            if j in prev:
                when, station, missing, sent = prev[j]
                if site == station and t - when <= 600:
                    rate = max(0, min(1, (missing - m) / sent))
            if active and not w & (1 << 21):
                ask = price(m, ask, margin(j, used + m), used, rate, 5)
            take = min(320 - used, ask)
            used += take
            choices.append((j, m, take))
            timely = take >= m and margin(j, used) >= 0
            reward += min(1, (1.0 if rate < 0 else rate) * take / m) * (
                int(timely) + 600 / (600 + m)
            )
            v = reward - used / 320
            if v > immediate + 1e-10:
                immediate, short = v, len(choices)
            if int(r["plan"]) & 2:
                bonus.append(continuation(g, ids, t, p, w, s, r, used))
                v += bonus[-1]
            if v > best + 1e-10 or not int(r["plan"]) & 2:
                best, keep = v, len(choices)
        assert ",".join(f"{j}-{take}" for j, m, take in choices[:keep]) == wire, (
            key(r),
            r["arm"],
            item,
            choices,
            keep,
        )
        for j, m, take in choices[:keep]:
            prev[j] = t, site, m, take
            tally["frames"] += take
            if 40000 <= t < 43000:
                tally["burst"] += take
        tally["batches"] += 1
        tally["multi"] += len(choices) > 1
        if bonus and len(choices) > 1:
            tally["mixed"] += bool(w & (1 << 21))
            tally["distinct"] += max(bonus) - min(bonus) > 1e-10
            tally["flipped"] += keep != short
        tally["stopped"] += keep < len(choices)
        tally["withheld"] += sum(z for _, _, z in choices[keep:])
    assert tally["frames"] == int(r["repair_frames"])
    return {
        k: tally[k]
        for k in (
            "frames",
            "batches",
            "multi",
            "stopped",
            "withheld",
            "burst",
            "mixed",
            "distinct",
            "flipped",
        )
    }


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
        ids = order(g, p, r["arm"])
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
    audit = {(key(r), r["arm"]): r for r in read(phase + "_audit")}
    by_arm = {(key(r), r["arm"]): r for r in rows}
    totals = []
    for p in [150, 200]:
        for arm in ARMS:
            sample = [x for x in results if x["period_ms"] == p and x["arm"] == arm]
            index = [(key({**x, "period_ms": str(p)}), arm) for x in sample]
            totals.append(
                {
                    "period_ms": p,
                    "arm": arm,
                    **{
                        k: sum(x[k] for x in sample)
                        for k in (
                            "ontime",
                            "last5",
                            "frames",
                            "batches",
                            "multi",
                            "stopped",
                            "withheld",
                            "mixed",
                            "distinct",
                            "flipped",
                        )
                    },
                    "repair_tx": sum(int(by_arm[i]["repair_tx"]) for i in index),
                    **{
                        k: sum(int(audit[i][k]) for i in index)
                        for k in (
                            "expired_at_admit",
                            "late_in_flight",
                            "unissued",
                            "undecoded",
                        )
                    },
                }
            )
    export(phase + "_totals", totals, write)
    print(
        phase,
        len(results),
        "exact orders and",
        sum(x["batches"] for x in results),
        "repair batches",
    )


if __name__ == "__main__":
    verify(sys.argv[1], "--write" in sys.argv, "--traces" in sys.argv)
