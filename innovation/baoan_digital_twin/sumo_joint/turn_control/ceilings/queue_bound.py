"""Exact assignment upper bound for fixed transport opportunities."""

import csv
import sys
from math import ceil

from run_oracle import ID, OUT, baseline, save, sha
from trace_audit import directory, table


def clocks(r):
    d = directory(r)
    assert sha(d / "packets.csv") == r["packet_sha256"]
    slots = table(d / "admission.csv")
    stamp = [-1] * len(slots)
    stop = round(float(r["deadline_s"]) * 1e9)
    for x in table(d / "packets.csv"):
        if x["event"] != "DECODE_DONE":
            continue
        t = round(1e9 * float(x["time_s"]))
        if t > stop:
            continue
        j = int(x["chunk"]) // 600
        assert stamp[j] < 0
        stamp[j] = t
    assert len(slots) * 600 == int(r["issued"]) and sum(
        t >= 0 for t in stamp
    ) * 600 == int(r["decoded"])
    return {
        **{k: r[k] for k in (*ID, "eligible", "generated", "packet_sha256")},
        "released": " ".join(x["released"] for x in slots),
        "decode_ns": " ".join(map(str, stamp)),
        "source": " ".join(x["source"] for x in slots),
    }


def solve(row):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    p = int(row["period_ms"])
    n = int(row["generated"]) // 600
    eligible = int(row["eligible"])
    release = np.fromstring(row["released"], sep=" ", dtype=np.int64)
    decoded = np.fromstring(row["decode_ns"], sep=" ", dtype=np.int64)
    current = np.fromstring(row["source"], sep=" ", dtype=np.int64)
    m = len(release)
    assert m == len(current) == len(decoded) and m <= n and len(set(current)) == m
    assert (release >= np.arange(1, m + 1)).all() and (release <= n).all()
    t = np.r_[decoded, np.full(n - m, -1, dtype=np.int64)]
    i = np.arange(n)
    j = np.arange(n)[:, None]
    delay = t[:, None] - (3160 + p * i) * 1000000
    good = t[:, None] >= 0
    ontime = good & (i < eligible) & (delay <= 10**9)
    allowed = i < np.r_[release, np.full(n - m, n)][:, None]
    # A source skipped r times cannot still be waiting beyond the 3 s cap.
    bounded = allowed & ((np.minimum(m, j) - i) * p <= 3000)
    base = np.r_[current, np.setdiff1d(i, current)]
    assert bounded[i, base].all() and np.all(delay[i, base][t >= 0] >= 0)
    count = int((t >= 0).sum())
    rank = ceil(0.95 * count)
    limit = count - rank

    def p95(order):
        return int(np.partition(delay[i, order][t >= 0], rank - 1)[rank - 1])

    cap = p95(base)
    late = good & (delay > cap)

    def stats(order):
        return int(ontime[i, order].sum()), int(late[i, order].sum())

    def best(a, b, mask=bounded):
        # Maximise a * ontime - b * late. Ties prefer fewer tail blocks.
        cost = np.where(mask, -a * ontime.astype(np.int64) + b * late, 10**13)
        _, y = linear_sum_assignment(cost)
        assert mask[i, y].all()
        return y

    def maximum(mask):
        return best(n + 1, 1, mask)

    relaxed = maximum(allowed)
    free = maximum(bounded)
    same = bounded.copy()
    same[:m, np.setdiff1d(i, current)] = False
    same_ids = maximum(same)
    feasible = maximum(bounded & (~late | late[i, base][:, None]))
    assert stats(feasible)[1] <= limit and stats(feasible)[0] >= stats(base)[0]
    # Integer upper certificate from Lagrange multipliers. No assumptions
    # about the convexity of the discrete feasible frontier.
    high = free
    low = feasible
    upper = stats(free)[0]
    if stats(free)[1] <= limit:
        feasible = free
    else:
        for _ in range(n):
            h, lh = stats(high)
            l, ll = stats(low)
            a, b = lh - ll, h - l
            if b <= 0:
                break
            y = best(a, b)
            obj, tail = stats(y)
            upper = min(upper, (a * obj - b * tail + b * limit) // a)
            if tail <= limit and obj > stats(feasible)[0]:
                feasible = y
            if upper == stats(feasible)[0] or a * obj - b * tail == a * l - b * ll:
                break
            if tail > limit:
                high = y
            else:
                low = y
    if upper > stats(feasible)[0]:
        # Resolve the small integrality gap with one tail-count constraint.
        from scipy.optimize import LinearConstraint, milp
        from scipy.sparse import coo_matrix

        # Dummy rows have identical costs and eligibility. Collapse them into one.
        jj, ii = np.where(bounded[: m + 1])
        cols = np.arange(len(ii))
        mat = coo_matrix(
            (
                np.r_[np.ones(2 * len(ii)), late[jj, ii]],
                (np.r_[jj, m + 1 + ii, np.full(len(ii), m + 1 + n)], np.tile(cols, 3)),
            ),
            shape=(m + 2 + n, len(ii)),
        ).tocsc()
        demand = np.r_[np.ones(m), n - m, np.ones(n)]
        result = milp(
            -ontime[jj, ii].astype(float),
            integrality=1,
            constraints=LinearConstraint(mat, np.r_[demand, 0], np.r_[demand, limit]),
            options={"mip_rel_gap": 0.0, "time_limit": 90},
        )
        if result.x is not None:
            take = result.x > 0.5
            order = ii[take]
            assert np.array_equal(jj[take][:m], i[:m]) and np.array_equal(
                np.sort(order), i
            )
            assert bounded[i, order].all() and stats(order)[1] <= limit
            if stats(order)[0] > stats(feasible)[0]:
                feasible = order
            if result.success:
                upper = stats(order)[0]
    assert (
        stats(base)[0]
        <= stats(feasible)[0]
        <= upper
        <= stats(free)[0]
        <= stats(relaxed)[0]
        <= min(count, eligible)
    )
    assert p95(feasible) <= cap
    return {
        **{k: row[k] for k in (*ID, "eligible")},
        "decoded_blocks": count,
        "actual": stats(base)[0],
        "p95_ms": round(cap / 1e6, 3),
        "same_ids": stats(same_ids)[0],
        "bounded": stats(free)[0],
        "relaxed": stats(relaxed)[0],
        "protected_feasible": stats(feasible)[0],
        "protected_upper": upper,
        "protected_p95_ms": round(p95(feasible) / 1e6, 3),
    }, " ".join(map(str, feasible[:m]))


def run(traces=False, write=False):
    refs = baseline()
    if traces:
        save("clocks", [clocks(r) for r in refs])
    results = []
    plans = []
    with (OUT / "clocks.csv").open() as stream:
        for raw, r in zip(csv.DictReader(stream), refs, strict=True):
            assert all(
                raw[k] == r[k] for k in (*ID, "eligible", "generated", "packet_sha256")
            )
            out, plan = solve(raw)
            assert (
                out["actual"] == int(r["ontime"])
                and abs(out["p95_ms"] - float(r["p95_ms"])) < 0.0011
            )
            results.append(out)
            plans.append({**{k: r[k] for k in ID}, "protected_order": plan})
    for name, data in [("queue", results), ("witness", plans)]:
        if write:
            save(name, data)
        else:
            with (OUT / (name + ".csv")).open() as f:
                for rec, row in zip(csv.DictReader(f), data, strict=True):
                    if name == "queue":
                        assert all(
                            rec[k] == str(v)
                            for k, v in row.items()
                            if k != "protected_p95_ms"
                        )
    print(
        "certified",
        len(results),
        "gap",
        sum(r["protected_upper"] - r["protected_feasible"] for r in results),
    )


if __name__ == "__main__":
    run("--traces" in sys.argv, "--write" in sys.argv)
