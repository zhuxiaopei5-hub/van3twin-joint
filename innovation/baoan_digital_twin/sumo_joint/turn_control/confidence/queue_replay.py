"""Apply both source-order policies to either recorded service clock, with outcomes hidden."""

from math import ceil

from replay_due import positions
from trace_audit import directory, table
from verify_conf import export, matched


def select(schedule, words, p, stop, policy):
    if policy not in ("rate", "conf"):
        raise ValueError(policy)
    new = policy == "conf"
    waiting = set()
    generated = 0
    ids = []
    for j, ((grant, finish), word) in enumerate(zip(schedule, words, strict=True)):
        while 3160 + generated * p <= round(grant, 5):
            waiting.add(generated)
            generated += 1
        oldest = min(waiting)
        spare = p == 200
        refill = word >> 24 & 7
        quality = word >> 29 & 3
        if spare:
            finish -= {7: 150, 3: 20 if new else 0}.get(refill, 0)
        age = finish - 3160 - p * oldest
        remaining = stop - grant
        debt = (j + 1 - oldest) * p
        work = p * len(waiting)
        allow = age <= 4500 and debt <= 3000
        if not spare:
            if remaining > 9000:
                allow |= debt <= 1500 and 3 * debt + work <= (
                    10500 if remaining > 24000 else 8500
                )
                if quality == 1 and work <= 6000:
                    allow |= debt <= (1800 if new and age > 6750 else 2100)
            if new and quality == 1 and work <= 4500 and age <= 4650:
                allow |= debt <= 2700
            if quality == 2 and work > 4500:
                allow = False
        chosen = oldest
        if allow:
            chosen = min((i for i in waiting if finish <= 4160 + p * i), default=oldest)
        waiting.remove(chosen)
        ids.append(chosen)
    return ids


def replay(r):
    d = directory(r)
    packets = table(d / "packets.csv")
    reports = {
        x["seq"]: int(x["bitmap"])
        for x in packets
        if x["event"] == "PC5_RX" and x["kind"] == "3"
    }
    words = [
        reports[x["seq"]]
        for x in packets
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"])
        for _ in range(int(x["bitmap"]) // 600)
    ]
    schedule, decoded = positions(r)
    actual = [int(a["source"]) for a in table(d / "admission.csv")]
    p = int(r["period_ms"])
    n = int(r["eligible"])
    for policy in ("rate", "conf"):
        ids = select(schedule, words, p, round(1000 * float(r["deadline_s"])), policy)
        assert len(set(ids)) == len(actual)
        delays = sorted(t - 3160 - p * ids[j] for j, t in decoded.items())
        delay = round(delays[ceil(0.95 * len(delays)) - 1], 3)
        ok = sum(ids[j] < n and t <= 4160 + p * ids[j] for j, t in decoded.items())
        if policy == r["arm"]:
            assert (
                ids == actual and ok == int(r["ontime"]) and delay == float(r["p95_ms"])
            )
        yield {
            **{
                k: r[k]
                for k in ("case", "period_ms", "run", "arm", "binary", "eligible")
            },
            "queue": policy,
            "changed": sum(i != j for i, j in zip(ids, actual, strict=True)),
            "ontime": ok,
            "ontime_pct": round(ok * 100 / n, 6),
            "p95_ms": delay,
        }


def run(phase):
    export(
        phase + "_replay",
        [a for r in matched(phase) if r["arm"] in ("rate", "conf") for a in replay(r)],
        True,
    )


if __name__ == "__main__":
    import sys

    run(sys.argv[1])
