"""Counterfactual source ordering, conditioned on the observed grants and decode times."""

import csv
import hashlib
from math import ceil
from statistics import median

from verify_timely import OUT, read

ROOT = OUT.parents[2] / "local/turn"


def load(d, name):
    with (d / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def replay(r):
    d = (
        ROOT
        / r["binary"][:16]
        / r["period_ms"]
        / r["run"]
        / r["case"]
        / r["arm"]
        / r["method"]
    )
    assert (
        hashlib.sha256((d / "packets.csv").read_bytes()).hexdigest()
        == r["packet_sha256"]
    )
    assert (
        hashlib.sha256((d / "admission.csv").read_bytes()).hexdigest() == r["admission"]
    )
    prefix = {x["seq"]: int(x["prefix"]) for x in load(d, "exit")}
    stamps = []
    dec = {}
    for x in load(d, "packets"):
        ms = float(x["time_s"]) * 1000
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"]):
            assert int(x["chunk"]) == 600 * len(stamps)
            for slot in range(1, 1 + int(x["bitmap"]) // 600):
                stamps.append((ms, prefix[x["seq"]] + 610 * slot))
        if x["event"] == "DECODE_DONE" and ms <= float(r["deadline_s"]) * 1000:
            dec[int(x["chunk"]) // 600] = ms
    assert len(stamps) * 600 == int(r["issued"]) and len(dec) * 600 == int(r["decoded"])
    p = int(r["period_ms"])
    n = int(r["generated"]) // 600
    outputs = []
    for rule in ("fifo", "bound", "symmetric"):
        queue = []
        src = []
        released = 0
        for serial, (ms, frames) in enumerate(stamps):
            # Source choice is made before looking up any decode timestamps.
            while released < n and 3160 + released * p <= ms + 1e-5:
                queue.append(released)
                released += 1
            chosen = queue[0]
            if rule != "fifo" and (serial - queue[0] + 1) * p <= 1000:
                latest = ms + 12 + frames * 0.243734286969 + 169.949926
                for i in queue:
                    if rule == "symmetric" and (i - serial) * p > 1000:
                        break
                    if 3160 + i * p + 1000 >= latest:
                        chosen = i
                        break
            queue.remove(chosen)
            src.append(chosen)
        assert (
            len(src) == len(set(src))
            and max((j - i) * p for j, i in enumerate(src)) <= 1000
        )
        ages = [t - 3160 - src[i] * p for i, t in dec.items()]
        eligible = int(r["eligible"])
        timely = sum(
            src[i] < eligible and t <= 4160 + src[i] * p for i, t in dec.items()
        )
        p95 = round(sorted(ages)[ceil(len(ages) * 0.95) - 1], 3)
        med = round(median(ages), 3)
        if rule == ("bound" if r["arm"] == "bound" else "fifo"):
            assert src == [int(x["source"]) for x in load(d, "admission")]
            assert (
                int(r["ontime"]) == timely
                and p95 == float(r["p95_ms"])
                and med == float(r["median_ms"])
            )
        outputs.append(
            {
                "case": r["case"],
                "period_ms": p,
                "run": r["run"],
                "arm": r["arm"],
                "rule": rule,
                "eligible": eligible,
                "ontime": timely,
                "ontime_pct": round(100 * timely / eligible, 6),
                "median_ms": med,
                "p95_ms": p95,
                "past_deadline_before_grant": sum(
                    ms > 4160 + src[i] * p for i, (ms, _) in enumerate(stamps)
                ),
                "unissued_eligible": eligible - sum(i < eligible for i in src),
                "max_behind_ms": max((j - i) * p for j, i in enumerate(src)),
                "max_ahead_ms": max((i - j) * p for j, i in enumerate(src)),
            }
        )
    return outputs


if __name__ == "__main__":
    data = [x for r in read("coverage") + read("remaining") for x in replay(r)]
    with (OUT / "queue_replay.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    print(
        "Verified live assignments, decode clocks and queue metrics for",
        len(data) // 3,
        "runs.",
    )
