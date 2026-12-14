"""Independent replay of the net-benefit selector, using causal inputs only."""

import csv
import math

from channels import POS
from layout import WORK
from turn_build import ROOT, sha


def replay(row, d, actions):
    focus = row["case"] == "R2_pass45"
    signals = WORK / "radar/intent.csv" if focus else ROOT / (row["case"] + ".csv")
    inputs = WORK / "pass45" if focus else ROOT.parent / "net_gain" / row["case"]
    cue = inputs / "obstacle.txt"
    ekf = inputs / "ekf.csv"
    assert sha(signals) == row["intent"] and sha(cue) == row["cue"]
    assert sha(ekf) == row["motion"] and sha(d / "common.txt") == row["observations"]
    data = list(csv.reader(ekf.read_text().splitlines()))
    intent = list(csv.reader(signals.read_text().splitlines()))
    tape = (d / "common.txt").read_text().splitlines()
    flags = cue.read_text().splitlines()
    history = {i: (0.0, 0.0, 0, 0.0) for i in POS if i > 1}
    anchor = previous = 0
    last = -100.0
    proactive = forced = withheld = 0
    margin = []
    for line, values, motion, hint, decision in zip(
        tape, flags, data, intent, actions, strict=True
    ):
        t, _, *powers = map(float, line.split())
        observed, mask, *forecast = values.split()
        h, now = float(observed), int(mask)
        masks = list(map(int, forecast))
        at, available, fix, x, y, vx, vy = map(float, motion)
        w = float(hint[-1])
        assert abs(t - at) < 1e-7 and fix <= available <= t + 1e-7 and h <= t
        assert abs(float(hint[0]) - t) < 1e-7 and float(hint[1]) <= t
        delta = t + 0.6 - fix
        dx, dy = (
            (delta, 0.0)
            if abs(w) < 1e-5
            else (math.sin(w * delta) / w, (1 - math.cos(w * delta)) / w)
        )
        future = (x + vx * dx - vy * dy, y + vy * dx + vx * dy, 1.8)
        costs = {}
        for i, (old, power, n, slope) in history.items():
            stamp, db = powers[2 * i - 4 : 2 * i - 2]
            if stamp > old:
                adjacent = stamp - old < 0.25
                n = n + 1 if adjacent else 1
                slope = min(2.0, max(-2.0, db - power)) if adjacent else 0.0
                history[i] = (stamp, db, n, slope)
            age = t - stamp
            if age >= 0.35 or db <= -85:
                continue
            pos = (x + vx * (stamp - fix), y + vy * (stamp - fix), 1.8)
            move = 20 * math.log10(math.dist(pos, POS[i]) / math.dist(future, POS[i]))
            corrected = db + 0.2 * slope + max(-0.6, min(move, 0.6))
            bit = 1 << (i - 2)
            onset = next(
                (
                    h + 0.1 * j - t
                    for j, m in enumerate(masks, 1)
                    if m & bit and not now & bit
                ),
                10.0,
            )
            risk = (
                100.0
                if now & masks[-1] & bit
                else 140.0 * max(0.0, 0.85 - onset) / 0.85
            )
            costs[i] = (
                600 / (1 + math.exp((corrected + 69.0) / 1.55))
                + risk
                + 30 * (age > 0.18)
            )
        scores = {}
        hold = anchor in costs
        for i, cost in costs.items():
            stamp, db, n, _ = history[i]
            if i != anchor:
                if t - stamp > 0.20 and db < -67.5:
                    continue
                if hold:
                    if t - stamp > 0.15 or db < -66.5:
                        continue
                    cost += 115 + 60 * (n < 2) + 70 * (previous == i and t - last < 1.5)
            scores[i] = cost
        best = min(scores, key=scores.get, default=0)
        assert best == int(decision["site"]), (
            row["case"],
            row["run"],
            t,
            best,
            decision["site"],
        )
        if best and best != anchor:
            if hold:
                proactive += 1
                margin.append(scores[anchor] - scores[best])
            elif anchor:
                forced += 1
            anchor, previous, last = best, anchor, t
        elif hold and min(costs.values()) < costs[anchor]:
            withheld += 1
    return {
        "decisions_checked": len(actions),
        "proactive_changes": proactive,
        "fallback_changes": forced,
        "min_proactive_margin": round(min(margin), 6) if margin else "",
        "held_despite_lower_raw_cost": withheld,
    }
