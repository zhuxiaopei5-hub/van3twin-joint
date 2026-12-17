"""Independently join decoded transport blocks with their original source times."""

import sys
from math import ceil

from check_traces import audit, directory, table
from verify_coverage import read as previous
from verify_due import export, key, matched


def count(r, phase):
    audit(r, phase)
    d = directory(r)
    admissions = table(d / "admission.csv")
    p = int(r["period_ms"])
    eligible = int(r["eligible"])
    clock = [int(x["source"]) for x in admissions]
    cutoff = float(r["deadline_s"]) * 1000
    assert len(set(clock)) == len(clock)
    issued = {i: float(x["time_s"]) * 1000 for i, x in zip(clock, admissions)}
    if r["arm"] == "due":
        # Independent bound on the number of positions by which a still
        # pending source can be bypassed. A shrinking bound is prospective.
        pending = set()
        generated = 0
        for j, x in enumerate(admissions):
            released = int(x["released"])
            pending.update(range(generated, released))
            generated = released
            if clock[j] != min(pending):
                debt = (j + 1 - min(pending)) * p
                assert debt == p or (
                    debt <= 1500 and 3 * debt + len(pending) * p <= 9000
                )
            pending.remove(clock[j])
        if pending:
            assert (len(clock) - min(pending)) * p <= 1500
    received = {}
    for x in table(d / "packets.csv"):
        if x["event"] != "DECODE_DONE" or float(x["time_s"]) * 1000 > cutoff:
            continue
        i = clock[int(x["chunk"]) // 600]
        assert i not in received
        if int(r["mode"]) & 8192:
            assert int(x["bitmap"]) == i + 2
        received[i] = float(x["time_s"]) * 1000
    assert len(received) * 600 == int(r["decoded"])
    delay = sorted(t - 3160 - i * p for i, t in received.items())
    assert round(delay[ceil(0.95 * len(delay)) - 1], 3) == float(r["p95_ms"])
    states = []
    for i in range(eligible):
        deadline = 4160 + i * p
        if i not in issued:
            state = "unissued"
        elif i not in received:
            state = "undecoded"
        elif received[i] <= deadline:
            state = "ok"
        elif issued[i] > deadline:
            state = "expired_at_admit"
        else:
            state = "late_in_flight"
        states.append(state)
    assert states.count("ok") == int(r["ontime"])
    assert states.count("unissued") == int(r["unissued_eligible"])
    return states, delay[-1]


def compute(phase, write):
    rows = (
        matched(phase)
        if phase != "prior"
        else [r for r in previous("routes") if r["arm"] == "joint"]
    )
    output = []
    ref = {}
    for r in sorted(rows, key=lambda x: x["arm"] != "joint"):
        states, worst = count(r, phase)
        if r["arm"] == "joint":
            ref[key(r)] = states
        pairs = list(zip(ref[key(r)], states, strict=True))
        output.append(
            {
                **{k: r[k] for k in ["case", "period_ms", "run", "arm", "eligible"]},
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
                "worst_decoded_ms": round(worst, 3),
            }
        )
    export(phase + "_audit", output, write)
    print(phase, len(rows), "packet traces verified", flush=True)


if __name__ == "__main__":
    for phase in sys.argv[1:]:
        compute(phase, True)
