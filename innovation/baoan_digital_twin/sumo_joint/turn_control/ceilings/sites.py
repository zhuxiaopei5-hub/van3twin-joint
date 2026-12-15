"""Check every oracle selector decision against the simulator's actual channel table."""

import csv
import json
import math
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

from run_oracle import EXE, ID, ROOT, baseline, save, sha
from trace_audit import directory, table

NODES = range(2, 7)


@lru_cache(None)
def powers(path):
    links = {n: ([], []) for n in NODES}
    with path.open() as f:
        for x in csv.DictReader(f):
            if x["radio"] == "0" and x["rx"] == "0":
                times, values = links[int(x["tx"])]
                times.append(float(x["time_s"]))
                values.append(20 + float(x["gain_db"]))
    return links


def loss(db):
    return 600 / (1 + math.exp((db + 69) / 1.55))


def check(r, verify=True):
    d = directory(r)
    args = json.loads((d / "manifest.json").read_text())["args"]
    path = (
        Path(dict(x.split("=", 1) for x in args)["--motionFile"]).parent
        / "channels.csv"
    )
    assert sha(path) == r["channel"]
    links = powers(path)
    tape = [
        list(map(float, x.split())) for x in (d / "common.txt").read_text().splitlines()
    ]
    decisions = {"loss": table(d / "decisions.csv")}
    for arm in ("now", "look", "joint", "power") if verify else ():
        raw = ROOT / sha(EXE)[:16] / r["period_ms"] / r["run"] / r["case"] / arm / "raw"
        decisions[arm] = table(raw / "decisions.csv")
        assert len(decisions[arm]) == len(tape)
    stop = float(r["deadline_s"])
    result = {
        "ticks": len(tape),
        "no_candidate": 0,
        "only_one": 0,
        "weak": 0,
        "avoidable": 0,
        "hidden": 0,
        "all_weak": 0,
        "power_site_changes": 0,
    }
    last = [0] * 7
    prev = [0] * 7
    slopes = [0] * 7
    errors = []
    for tick, line in enumerate(tape):
        now = line[0]
        site = int(decisions["loss"][tick]["site"])
        seen = []
        forecast = {}
        for n in NODES:
            stamp, db = line[2 * n - 2 : 2 * n]
            if now - stamp < 0.35 and db > -85:
                seen.append(n)
            if stamp > last[n]:
                slopes[n] = (
                    max(-2, min(2, db - prev[n])) if stamp - last[n] < 0.25 else 0
                )
                last[n], prev[n] = stamp, db
            times, values = links[n]
            forecast[n] = [
                values[bisect_right(times, min(stop, now + 0.1 * j) + 1e-10) - 1]
                for j in range(4)
            ]
        result["no_candidate"] += int(not seen)
        result["only_one"] += int(len(seen) == 1)
        assert site == 0 or site in seen
        for a, ticks in decisions.items():
            selected = int(ticks[tick]["site"])
            if a in ("loss", "power"):
                assert selected == 0 or selected in seen
                if a == "power":
                    result["power_site_changes"] += int(selected != site)
            elif not seen:
                assert selected == 0
            else:
                costs = {
                    n: loss(forecast[n][0])
                    if a == "now"
                    else sum(map(loss, forecast[n])) / 4
                    for n in seen
                }
                assert (
                    selected in costs and costs[selected] <= min(costs.values()) + 1e-8
                ), (tick, a, selected, costs)
        if site and now + 0.3 <= stop:
            estimated = prev[site] + 3 * max(-0.8, min(0.3, slopes[site]))
            errors.append(abs(forecast[site][3] - estimated))
        if not site or forecast[site][0] < -67:
            result["weak"] += 1
            if any(forecast[n][0] >= -67 for n in seen):
                result["avoidable"] += 1
            elif any(forecast[n][0] >= -67 for n in NODES):
                result["hidden"] += 1
            else:
                result["all_weak"] += 1
    return {
        **{k: r[k] for k in ID},
        **result,
        "forecast_n": len(errors),
        "abs_error_sum_db": round(sum(errors), 6),
    }


if __name__ == "__main__":
    save("sites", [check(r) for r in baseline()])
