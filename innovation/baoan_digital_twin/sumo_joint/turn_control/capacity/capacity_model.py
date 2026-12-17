"""Training uses archived loss runs only. Online features are available at grant time."""

import csv
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"


def cell(p, word, slow):
    return p, (word >> 29) & 3, (word >> 24) & 7, int(slow)


def forecast_clock(p, nominal, word, index):
    q, ref = (word >> 29) & 3, (word >> 24) & 7
    return (
        nominal
        - 9.95
        + (300 if q == 0 and ref == 3 and index else 0)
        - (150 if ref == 7 and p == 200 else 0)
    )


def bucket(lag, left):
    return max(0, min(20, math.floor(lag / 1000))), max(
        0, min(9, math.floor(left / 5000))
    )


def samples(rows, inputs):
    rates = defaultdict(list)
    tails = defaultdict(list)
    for r in rows:
        g, d = inputs(r)
        p = int(r["period_ms"])
        stop = round(float(r["deadline_s"]) * 1000)
        for j, (t, nom, w, k, c) in enumerate(g):
            if not k and t + 1000 <= stop:
                key = cell(p, w, j >= 10 and t - g[j - 10][0] > 2100)
                rates[key].append(
                    sum(t <= d.get(i, math.inf) <= t + 1000 for i in range(j, len(g)))
                )
            if p == 150:
                lag = forecast_clock(p, nom, w, k) - 3160 - p * j
                last = min(j + max(1, int(lag / p)), len(g) - 1)
                peak = max(
                    [lag] + [d[i] - 3160 - i * p for i in range(j, last + 1) if i in d]
                )
                tails[bucket(lag, stop - t)].append(
                    (float(r["p95_ms"]) - lag, peak - lag)
                )
    return rates, tails


def train():
    from replay_loss import inputs
    from run_oracle import baseline

    rows = baseline()
    assert {int(r["run"]) for r in rows} == set(range(621, 626))
    rates, tails = samples(rows, inputs)
    with (ROOT / "rates.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["period_ms", "quality", "refill", "slow", "n", "blocks"])
        for key, a in sorted(rates.items()):
            w.writerow([*key, len(a), round(mean(a), 2)])
    with (ROOT / "margins.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["lag_s", "remaining_bin", "n", "margin_ms", "growth_ms"])
        for key, a in sorted(tails.items()):
            w.writerow([*key, len(a), *[round(mean(v), 1) for v in zip(*a)]])


@lru_cache(None)
def tables():
    with (ROOT / "rates.csv").open() as f:
        rates = {tuple(map(int, x[:4])): float(x[-1]) for x in list(csv.reader(f))[1:]}
    with (ROOT / "margins.csv").open() as f:
        tails = {
            tuple(map(int, x[:2])): tuple(map(float, x[-2:]))
            for x in list(csv.reader(f))[1:]
        }
    return rates, tails


def predict(p, w, slow):
    rates = tables()[0]
    return rates.get(cell(p, w, slow), 4.0)


def select(
    p,
    t,
    nom,
    w,
    k,
    j,
    pending,
    rate,
    stop,
    *,
    terminal=True,
    risk=True,
    growth_guard=True,
):
    f = forecast_clock(p, nom, w, k)
    if p == 150:
        f += 20
    head = pending[0]
    candidate = next((i for i in pending if 4160 + i * p >= f), head)
    debt = (j + 1 - head) * p
    lag = f - 3160 - j * p
    left = stop - t
    if p == 150:
        margin, growth = tables()[1].get(bucket(lag - 20, left), (0.0, 0.0))
        cap = margin if lag < 3500 or not growth_guard else margin - 0.5 * growth - 500
        if lag > 7500 and left > 20000:
            cap -= 300
        borrow = debt <= cap
        closing = left <= 4000 or left * rate <= 70 * j
    else:
        borrow = f - 3160 - head * p <= 4400 + 150 * (rate - 4.0)
        closing = left * rate <= 60 * j
    allow = (
        (borrow or (closing and terminal) or not risk) and debt <= 3000 and f <= stop
    )
    return candidate if allow else head


if __name__ == "__main__":
    train()
