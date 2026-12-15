"""Separate causal ordering on each received grant from scoring on decode logs."""

import sys
from math import ceil

from coverage_guard.coding import parity
from replay_due import positions
from trace_audit import directory, table
from verify_due import key
from verify_loss import export, matched

# Three factors: a recovery reserve, a limit on old work, and one-step
# deadline loss near the service boundary. The baseline has none enabled.
RESERVE, PROTECT, RESCUE = 1, 2, 4
FULL = RESERVE | PROTECT | RESCUE


def choose(pending, serial, p, stop, grant, estimate, word, index, cost, flags):
    """Input is only the current grant, already released sources and its PC5 word."""
    head = pending[0]
    remaining = stop - grant
    debt = (serial + 1 - head) * p
    work = len(pending) * p
    q, refill = word >> 29 & 3, word >> 24 & 7
    if p == 200 and refill == 7:
        estimate -= 150
    risky = q == 0 and refill == 3 and index > 0
    if flags & RESERVE and risky:
        estimate += 340
    age = estimate - 3160 - head * p
    allowed = age <= 4500 and debt <= 3000
    if p == 150:
        if remaining > 9000:
            allowed |= debt <= 1500 and 3 * debt + work <= (
                10500 if remaining > 24000 else 8500
            )
            allowed |= q == 1 and work <= 6000 and debt <= 2100
        if q == 2 and work > 4500:
            allowed = False
    target = next((i for i in pending if 4160 + i * p >= estimate), head)
    due = min(stop, 4160 + p * target)
    event = "base"
    if (
        p == 150
        and flags & PROTECT
        and remaining > 2000
        and age > 8500
        and allowed
        and target != head
    ):
        allowed = False
        event = "protect"
    if flags & RESCUE:
        if (
            p == 150
            and remaining <= 2000
            and not allowed
            and debt <= 1200
            and target != head
            and estimate <= due < estimate + cost
        ):
            event = "rescue"
            allowed = True
        if estimate > stop:
            allowed = False
    return (target if allowed else head), event, risky


def replay(grants, p, stop, flags):
    pending = []
    released = 0
    ids = []
    events = []
    for j, (grant, estimate, word, index, cost) in enumerate(grants):
        count = int(1 + (round(grant, 5) - 3160) // p)
        pending.extend(range(released, count))
        released = count
        choice, kind, risky = choose(
            pending, j, p, stop, grant, estimate, word, index, cost, flags
        )
        assert (j - choice) * p <= 3000
        pending.remove(choice)
        ids.append(choice)
        events.append((kind, risky))
    return ids, events


def inputs(r):
    log = table(directory(r) / "packets.csv")
    words = {}
    batch = []
    for x in log:
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            words[x["seq"]] = int(x["bitmap"])
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"]):
            cost = 12 + (602 + parity(r["mode"], x["seq"])) * 0.243734286969
            batch.extend(
                (words[x["seq"]], i, cost) for i in range(int(x["bitmap"]) // 600)
            )
    schedule, decoded = positions(r)
    return [(*g, *w) for g, w in zip(schedule, batch, strict=True)], decoded


def score(r, live):
    p = int(r["period_ms"])
    stop = round(1000 * float(r["deadline_s"]))
    n = int(r["eligible"])
    grants, decoded = inputs(r)
    source = lambda row: [
        int(x["source"]) for x in table(directory(row) / "admission.csv")
    ]
    original = source(r)
    for flags in range(8):
        ids, events = replay(grants, p, stop, flags)
        delays = sorted(t - 3160 - p * ids[i] for i, t in decoded.items())
        ok = {
            ids[i] for i, t in decoded.items() if ids[i] < n and t <= 4160 + p * ids[i]
        }
        delay = round(delays[ceil(0.95 * len(delays)) - 1], 3)
        rescued = [ids[i] for i, (kind, _) in enumerate(events) if kind == "rescue"]
        if flags in (0, FULL):
            row = r if not flags else live
            assert (
                ids == source(row)
                and len(ok) == int(row["ontime"])
                and delay == float(row["p95_ms"])
            )
        if not flags:
            baseline = ok
        yield {
            **{k: r[k] for k in ("case", "period_ms", "run", "binary", "eligible")},
            "flags": flags,
            "ontime": len(ok),
            "ontime_pct": round(100 * len(ok) / n, 6),
            "p95_ms": delay,
            "worst_ms": round(delays[-1], 3),
            "rescued": len(ok - baseline),
            "displaced": len(baseline - ok),
            "changed": sum(x != y for x, y in zip(ids, original, strict=True)),
            "risk_positions": sum(risk for _, risk in events),
            "protected": sum(kind == "protect" for kind, _ in events),
            "attempted": len(rescued),
            "rescue_ok": len(ok.intersection(rescued)),
            "unissued_eligible": n - sum(i < n for i in ids),
            "last2s_ok": sum(4160 + i * p > stop - 2000 for i in ok),
        }


def run(phase):
    rows = matched(phase)
    live = {key(r): r for r in rows if r["arm"] == "loss"}
    export(
        phase + "_replay",
        [x for r in rows if r["arm"] == "rate" for x in score(r, live[key(r)])],
        True,
    )


if __name__ == "__main__":
    run(sys.argv[1])
