"""Time-resolved R5 service including gaps away from the end of the route."""

import hashlib
import itertools
from collections import defaultdict

from replay_queue import ROOT, load
from verify_timely import output, read


def gap_trace(r):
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
    events = load(d, "packets")
    end = float(r["deadline_s"])
    times = [
        float(x["time_s"])
        for x in events
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= end
    ]
    assert len(times) * 600 == int(r["decoded"])
    labels = ["case", "period_ms", "run", "arm"]
    meta = {k: r[k] for k in labels}

    def segment(start, stop):
        z = [start] + [t for t in times if start < t < stop] + [stop]
        gap, left, right = max((b - a, a, b) for a, b in itertools.pairwise(z))
        interval = [x for x in events if left < float(x["time_s"]) < right]
        return {
            **meta,
            "start": start,
            "stop": stop,
            "gap_s": round(gap, 6),
            "from_s": round(left, 6),
            "to_s": round(right, 6),
            "reports": sum(
                x["event"] == "PC5_RX" and x["kind"] == "3" for x in interval
            ),
            "tx_probes": sum(x["event"] == "PROBE_TX" for x in interval),
            "rx_probes": sum(x["event"] == "PROBE_RX" for x in interval),
        }

    intervals = [segment(3.16, end), segment(46.7, end)]
    bins = defaultdict(int)
    for t in times:
        bins[int((end - t) / 0.5)] += 1
    return intervals, [
        {**meta, "end_s": round(end - 0.5 * i, 1), "decoded": bins[i]}
        for i in reversed(range(48))
    ]


if __name__ == "__main__":
    intervals = []
    bins = []
    for r in read("coverage"):
        if r["arm"] == "wide":
            g, b = gap_trace(r)
            intervals.extend(g)
            bins.extend(b)
    output("gaps", intervals, True)
    output("bins", bins, True)
