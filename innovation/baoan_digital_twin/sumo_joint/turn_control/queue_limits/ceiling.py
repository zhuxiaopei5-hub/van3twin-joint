"""Offline assignment bound. The solver never runs in the online scheduler."""

import hashlib

import numpy as np
from replay_queue import ROOT, load
from scipy.optimize import linear_sum_assignment
from verify_limits import key, output, read


def optimum(period, released, finishes, eligible, columns, cap):
    # Every issued slot gets a distinct original source, including lost slots.
    # Unassigned sources and undecoded transport blocks score zero.
    i = np.arange(len(released))[:, None]
    j = np.arange(columns)[None, :]
    offset = (j - i) * period
    feasible = (
        (j < np.asarray(released)[:, None])
        & (offset >= -1000)
        & (offset <= np.broadcast_to(cap, (len(i),))[:, None])
    )
    assert np.all(np.diag(feasible))  # FIFO witness
    success = (j < eligible) & (np.asarray(finishes)[:, None] <= 4160 + j * period)
    cost = np.where(feasible, -success.astype(int), columns + 1)
    a, b = linear_sum_assignment(cost)
    assert len(a) == len(released) and np.all(feasible[a, b])
    return int(success[a, b].sum())


def measure(r):
    d = (
        ROOT
        / r["binary"][:16]
        / r["period_ms"]
        / r["run"]
        / r["case"]
        / r["arm"]
        / r["method"]
    )
    for name, field in [("packets", "packet_sha256"), ("admission", "admission")]:
        assert (
            hashlib.sha256((d / (name + ".csv")).read_bytes()).hexdigest() == r[field]
        )
    n = int(r["generated"]) // 600
    eligible = int(r["eligible"])
    p = int(r["period_ms"])
    rows = load(d, "admission")
    issued = len(rows)
    finishes = np.full(issued, np.inf)
    released = [int(x["released"]) for x in rows]
    caps = []
    reports = {}
    for x in load(d, "packets"):
        seq = x["seq"]
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[seq] = int(x["bitmap"])
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"]):
            word = reports[seq]
            for _ in range(int(x["bitmap"]) // 600):
                j = len(caps)
                waiting = (released[j] - j) * p
                level = (word >> 24) & 7
                flexible = 1000 < waiting <= 4000 and (word >> 22) & 3 == 0
                caps.append({3: 2000, 7: 3000}.get(level, 1000) if flexible else 1000)
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= float(r["deadline_s"]):
            finishes[int(x["chunk"]) // 600] = float(x["time_s"]) * 1000
    assert len(caps) == issued and np.isfinite(finishes).sum() * 600 == int(
        r["decoded"]
    )
    assert caps.count(2000) == int(r["two_sec"]) and caps.count(3000) == int(
        r["three_sec"]
    )
    args = (p, released, finishes, eligible, n)
    scores = {
        label: optimum(*args, w)
        for label, w in [("symmetric", 1000), ("adaptive", caps), ("three_sec", 3000)]
    }
    return (
        dict(zip(("case", "period_ms", "run"), key(r)))
        | {"eligible": eligible}
        | scores
    )


if __name__ == "__main__":
    output(
        "ceilings", [measure(r) for r in read("routes") if r["arm"] == "adaptive"], True
    )
