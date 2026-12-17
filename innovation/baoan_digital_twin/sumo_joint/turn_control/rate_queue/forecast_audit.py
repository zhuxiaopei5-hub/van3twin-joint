"""Recompute coverage flags from past probes, then score against later paired probes."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from trace_audit import directory, table
from verify_rate import export, matched


def forecasts(tape, cues, tx, high, predict, robust=False):
    last = [0.0] * 7
    previous = [0.0] * 7
    slope = [0.0] * 7
    older = [0.0] * 7
    seen = [0] * 7
    clear_time = [0.0] * 7
    old = 0
    for i, (sample, cue) in enumerate(zip(tape, cues, strict=True)):
        now = sample[0]
        t = float(cue[0])
        blocked = int(cue[1])
        assert 0 <= now - t <= 0.101 and len(cue) == 12
        for n in range(2, 7):
            bit = 1 << (n - 2)
            if old & bit and not blocked & bit:
                clear_time[n] = t
            stamp, power = sample[2 * n - 2 : 2 * n]
            assert stamp <= now
            if stamp > last[n]:
                adjacent = stamp - last[n] < 0.25
                older[n] = slope[n] if adjacent else 0.0
                slope[n] = max(-2.0, min(2.0, power - previous[n])) if adjacent else 0.0
                seen[n] = seen[n] + 1 if adjacent else 1
                last[n] = stamp
                previous[n] = power
        old = blocked
        if i not in tx:
            continue
        x = tx[i]
        n = int(x["target"]) & 7
        q = (int(x["bitmap"]) >> 29) & 3
        assert abs(float(x["time_s"]) - now) < 1e-7
        if not n:
            assert q == 0
            continue
        bit = 1 << (n - 2)
        horizon = min(
            [t + 0.1 * j - now for j, z in enumerate(cue[2:], 1) if int(z) & bit],
            default=10.0,
        )
        power = previous[n]
        forecast = power + 3 * min(0.3, max(-0.8, slope[n])) if predict else power
        fresh = now - last[n] <= 0.15 and seen[n] >= 2 and last[n] > clear_time[n]
        if robust:
            trend = forecast
            forecast = power
            if seen[n] >= 3 and now - last[n] <= 0.15 and slope[n] * older[n] > 0:
                forecast += 1.5 * min(0.3, max(-0.8, (older[n] + slope[n]) / 2))
            if (
                high
                and fresh
                and forecast < -66
                and slope[n] < -0.35
                and older[n] < -0.2
            ):
                assert (int(x["bitmap"]) >> 18) & 7 <= 1
                assert not (int(x["bitmap"]) >> 24) & 7
        decision = (
            min(forecast, trend) if robust and high else trend if robust else forecast
        )
        clear = fresh and not blocked & bit and (not predict or horizon > 0.35)
        fast = (
            clear
            and decision >= -65.5
            and power >= -66
            and not (int(x["seq"]) >> 13) & 3
        )
        slow = high and (not clear or decision < -67)
        assert q == (1 if fast else 2 if slow else 0), (i, n, q, power, forecast)
        yield i, n, q, power, forecast


def inspect(r):
    d = directory(r)
    args = json.loads((d / "manifest.json").read_text())["args"]
    path = Path(next(x.split("=", 1)[1] for x in args if x.startswith("--cuePath=")))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == r["cue"]
    cues = [line.split() for line in path.read_text().splitlines()]
    tape = [
        list(map(float, line.split()))
        for line in (d / "common.txt").read_text().splitlines()
    ]
    tx = {
        int(x["seq"]) >> 15: x
        for x in table(d / "packets.csv")
        if x["event"] == "PC5_TX" and x["kind"] == "3"
    }
    predictions = list(
        forecasts(
            tape,
            cues,
            tx,
            r["period_ms"] == "150",
            bool(int(r["mode"]) & (1 << 17)),
            r["arm"] == "conf",
        )
    )
    # Never use these later observations to score an online decision.
    by_class = [Counter() for _ in range(3)]
    for i, n, q, power, prediction in predictions:
        c = by_class[q]
        c["reports"] += 1
        if i + 3 >= len(tape):
            continue
        after = tape[i + 3]
        stamp, value = after[2 * n - 2 : 2 * n]
        if after[0] - stamp > 0.1:
            continue
        c["observed"] += 1
        c["weak"] += int(value < -67)
        c["abs_error"] += abs(value - prediction)
        c["hold_error"] += abs(value - power)
    for j, c in enumerate(by_class):
        yield {
            **{k: r[k] for k in ("case", "period_ms", "run", "arm", "binary")},
            "quality": j,
            **{
                k: round(c[k], 6)
                for k in ("reports", "observed", "weak", "abs_error", "hold_error")
            },
        }


if __name__ == "__main__":
    phase = sys.argv[1]
    export(
        phase + "_forecast",
        [
            a
            for r in matched(phase)
            if r["arm"] in ("rate", "instant")
            for a in inspect(r)
        ],
        True,
    )
