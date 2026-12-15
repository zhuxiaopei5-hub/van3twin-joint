"""Per-source attribution and a separate replay using only past queue and report state."""

import sys
from collections import Counter
from math import ceil
from statistics import mean

from audit_due import count
from replay_due import positions
from trace_audit import directory, table
from verify_age import export, matched
from verify_due import key
from verify_due import read as old


def select(schedule, quality, period, stop, arm):
    """Compute source IDs. No received/decoded packet history can enter this function."""
    if arm not in {"due", "age", "guard", "wide_age", "guard_est"}:
        raise ValueError(arm)
    waiting = set()
    gen = 0
    order = []
    for j, ((grant, finish), q) in enumerate(zip(schedule, quality, strict=True)):
        while 3160 + period * gen <= round(grant, 5):
            waiting.add(gen)
            gen += 1
        oldest = min(waiting)
        spare = period > 12 + 610 * 0.243734286969
        if spare and arm in ("age", "guard_est") and q == 7:
            finish -= 150
        debt = (j - oldest + 1) * period
        work = period * len(waiting)
        projected = finish - 3160 - period * oldest
        remaining = stop - grant
        if arm == "due":
            allow = debt == period or (debt <= 1500 and 3 * debt + work <= 9000)
        elif projected <= 4500:
            allow = debt <= (1500 if arm in ("guard", "guard_est") else 3000)
        else:
            allow = (
                not spare
                and remaining > 9000
                and debt <= 1500
                and 3 * debt + work <= (10500 if remaining > 24000 else 8500)
            )
        choice = oldest
        if allow:
            choice = min(
                (i for i in waiting if 4160 + i * period >= finish), default=oldest
            )
        waiting.remove(choice)
        order.append(choice)
    return order


def inspect(r, phase):
    states, _ = count(r, phase)
    d = directory(r)
    packets = table(d / "packets.csv")
    requests = {
        x["seq"]: (int(x["bitmap"]) >> 24) & 7
        for x in packets
        if x["event"] == "PC5_RX" and x["kind"] == "3"
    }
    flags = [
        requests[x["seq"]]
        for x in packets
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"])
        for _ in range(int(x["bitmap"]) // 600)
    ]
    repair = Counter(
        int(x["chunk"]) // 600
        for x in packets
        if x["event"] == "WIRE_TX" and x["kind"] == "8" and int(x["target"])
    )
    s, dec = positions(r)
    p = int(r["period_ms"])
    seq = select(s, flags, p, round(1000 * float(r["deadline_s"])), r["arm"])
    assert seq == [int(x["source"]) for x in table(d / "admission.csv")]
    per = sorted(
        (
            finish - 3160 - p * seq[j],
            s[j][0] - 3160 - p * seq[j],
            finish - s[j][0],
            repair[j] > 0,
        )
        for j, finish in dec.items()
    )
    tail = per[ceil(0.95 * len(per)) - 1 :]
    assert round(tail[0][0], 3) == float(r["p95_ms"])
    assert all(abs(x - a - b) < 1e-6 and a >= -1e-6 and b >= 0 for x, a, b, _ in per)
    return states, {
        "tail_n": len(tail),
        "tail_with_repair": sum(x[3] for x in tail),
        "queue_sum_ms": round(sum(x[1] for x in tail), 6),
        "service_sum_ms": round(sum(x[2] for x in tail), 6),
        "p95_ms": r["p95_ms"],
        "max_ms": round(per[-1][0], 3),
        "tail_mean_ms": round(mean(x[0] for x in tail), 6),
    }


def run(phase):
    rows = old("routes") if phase == "prior" else matched(phase)
    ref = {}
    out = []
    for r in sorted(rows, key=lambda x: x["arm"] != "due"):
        if r["arm"] not in ["due", "age", "guard", "wide_age"]:
            continue
        states, detail = inspect(r, phase)
        if r["arm"] == "due":
            ref[key(r)] = states
        pairs = list(zip(ref[key(r)], states, strict=True))
        out.append(
            {
                **{k: r[k] for k in ("case", "period_ms", "run", "arm", "eligible")},
                **{
                    k: states.count(k)
                    for k in [
                        "ok",
                        "unissued",
                        "undecoded",
                        "expired_at_admit",
                        "late_in_flight",
                    ]
                },
                "rescued": sum(a != "ok" and b == "ok" for a, b in pairs),
                "displaced": sum(a == "ok" and b != "ok" for a, b in pairs),
                **detail,
            }
        )
    export(phase + "_audit", out, True)
    print(
        phase,
        len(out),
        "source orders, packet traces and tail components verified",
        flush=True,
    )


if __name__ == "__main__":
    for phase in sys.argv[1:]:
        run(phase)
