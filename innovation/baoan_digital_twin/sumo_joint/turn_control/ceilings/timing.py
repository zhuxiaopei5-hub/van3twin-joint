"""Fixed-grant ablation. Compare estimated vs realised completion at the same slot."""

from math import ceil

from replay_loss import FULL, choose, inputs
from run_oracle import ID, baseline, save
from trace_audit import directory, table


def assign(grants, period, stop, *, relax=False, realised=None):
    pending = []
    order = []
    released = 0
    for j, (t, f, word, idx, cost) in enumerate(grants):
        count = 1 + int((round(t, 5) - 3160) // period)
        pending.extend(range(released, count))
        released = count
        refill = (word >> 24) & 7
        ordinary = (word >> 29) & 3 == 0
        reserve = (340 if ordinary and refill == 3 and idx else 0) - (
            150 if period == 200 and refill == 7 else 0
        )
        if realised is not None:
            f = realised.get(j, stop + 1000) - reserve
        if relax:
            # Only the hard displacement and generation limits, no early guards.
            choice = pending[0]
            if (j + 1 - choice) * period <= 3000 and f + reserve <= stop:
                choice = next(
                    (i for i in pending if 4160 + i * period >= f + reserve), choice
                )
        else:
            choice, _, _ = choose(pending, j, period, stop, t, f, word, idx, cost, FULL)
        assert (j - choice) * period <= 3000
        pending.remove(choice)
        order.append(choice)
    return order


def compare(r):
    grants, dec = inputs(r)
    p = int(r["period_ms"])
    stop = round(float(r["deadline_s"]) * 1000)
    n = int(r["eligible"])
    for policy in ("loss", "timing", "greedy", "both"):
        ids = assign(
            grants,
            p,
            stop,
            relax=policy in ("greedy", "both"),
            realised=dec if policy in ("timing", "both") else None,
        )
        delays = sorted(t - 3160 - p * ids[j] for j, t in dec.items())
        ok = sum(ids[j] < n and t <= 4160 + p * ids[j] for j, t in dec.items())
        p95 = round(delays[ceil(0.95 * len(delays)) - 1], 3)
        if policy == "loss":
            assert ids == [
                int(x["source"]) for x in table(directory(r) / "admission.csv")
            ]
            assert int(r["ontime"]) == ok and float(r["p95_ms"]) == p95
        yield {
            **{k: r[k] for k in ID},
            "policy": policy,
            "ontime": ok,
            "p95_ms": p95,
            "order": " ".join(map(str, ids)),
        }


if __name__ == "__main__":
    save("timing", [row for r in baseline() for row in compare(r)])
