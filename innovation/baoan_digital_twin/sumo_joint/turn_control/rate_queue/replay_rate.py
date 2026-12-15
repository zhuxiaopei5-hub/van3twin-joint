"""Attribute queue effects on fixed measured grants. Never feed outcomes back."""

import sys
from collections import Counter
from math import ceil

from audit_age import select
from replay_due import positions
from trace_audit import directory, table
from verify_rate import export, matched


def repair_costs(r, d, packets):
    # Reconcile each repair against the original grant, even if its AP changed.
    power = {a["seq"]: float(a["rssi"]) for a in table(d / "decisions.csv")}
    labels = []
    repairs = Counter()
    for x in packets:
        if x["event"] != "WIRE_TX" or not int(x["target"]):
            continue
        i = int(x["chunk"]) // 600
        size = int(x["bitmap"])
        if x["kind"] == "5":
            assert i == len(labels)
            db = power[x["seq"]]
            band = "strong" if db >= -65.5 else "mid" if db >= -67 else "weak"
            labels.extend([band] * (size // 600))
        elif x["kind"] == "8":
            repairs[labels[i]] += size
    assert sum(repairs.values()) == int(r["repair_tx"])
    assert len(labels) * 600 == int(r["issued"])
    return {
        **{b + "_blocks": labels.count(b) for b in ("strong", "mid", "weak")},
        **{b + "_repair": repairs[b] for b in ("strong", "mid", "weak")},
    }


def replay(r):
    d = directory(r)
    packets = table(d / "packets.csv")
    tx = {
        q["seq"]: int(q["bitmap"])
        for q in packets
        if q["event"] == "PC5_RX" and q["kind"] == "3"
    }
    flags = [
        (tx[q["seq"]] >> 24) & 7
        for q in packets
        if q["event"] == "WIRE_TX" and q["kind"] == "5" and int(q["target"])
        for _ in range(int(q["bitmap"]) // 600)
    ]
    schedule, decoded = positions(r)
    p = int(r["period_ms"])
    ids = select(schedule, flags, p, round(1000 * float(r["deadline_s"])), "age")
    real = [int(x["source"]) for x in table(d / "admission.csv")]
    count = sum(
        ids[j] < int(r["eligible"]) and t <= 4160 + p * ids[j]
        for j, t in decoded.items()
    )
    delays = sorted(t - 3160 - p * ids[j] for j, t in decoded.items())
    delay = round(delays[ceil(0.95 * len(delays)) - 1], 3)
    if p == 200 or r["arm"] == "age":
        assert real == ids and count == int(r["ontime"]) and delay == float(r["p95_ms"])
    return {
        **{k: r[k] for k in ("case", "run", "period_ms", "arm", "binary", "eligible")},
        **repair_costs(r, d, packets),
        "changed_slots": sum(i != j for i, j in zip(ids, real, strict=True)),
        "replay_ok": count,
        "replay_pct": round(count * 100 / int(r["eligible"]), 6),
        "replay_p95_ms": delay,
        "queue_delta_blocks": int(r["ontime"]) - count,
        "queue_delta_ms": round(float(r["p95_ms"]) - delay, 3),
    }


if __name__ == "__main__":
    phase = sys.argv[1]
    export(
        phase + "_replay",
        [replay(r) for r in matched(phase) if r["arm"] in ("age", "instant", "rate")],
        True,
    )
