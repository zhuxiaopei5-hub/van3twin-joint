"""Reconcile reports, grants, 100 ms transmit bins and per-block decode clocks."""

import csv
from collections import Counter
from math import ceil
from statistics import median

from horizon.accounting import no_end
from turn_build import ROOT


def load(d, name):
    with (d / name).open() as f:
        return list(csv.DictReader(f))


def check(row, bends, *, directory=None, source=None):
    p = int(row["period_ms"])
    n = int(row["generated"]) // 600
    end = float(row["deadline_s"])
    d = ROOT / row["binary"][:16] / str(p) / str(row["run"]) / row["case"] / row["method"]
    if directory is not None:
        d = directory
    if source is None:
        source = range(n)
    meta = {k: row[k] for k in ["case", "period_ms", "run", "method"]}
    limits = {r["seq"]: r for r in load(d, "exit.csv")}
    reports = {}
    issued = {}
    decoded = {}
    changes = []
    repairs = Counter()
    last_probe = 0.0
    probe_tx = []
    for r in load(d, "packets.csv"):
        event = r["event"]
        t = float(r["time_s"])
        seq = r["seq"]
        site = int(r["target"])
        base = int(r["chunk"]) // 600
        if event == "PROBE_RX":
            last_probe = t
        if event == "PROBE_TX":
            probe_tx.append(t)
        if event == "PC5_RX" and r["kind"] == "3":
            assert float(r["send_time_s"]) <= t and r["packet_bytes"] == "32"
            reports[seq] = r
        elif event == "WIRE_TX" and site:
            assert site == (int(reports[seq]["target"]) & 7)
            if not changes or changes[-1][1] != site:
                changes.append((t, site))
            size = int(r["bitmap"])
            if r["kind"] == "5":
                assert base == len(issued) and size == int(limits[seq]["limit"]) * 600
                for b in range(base, base + size // 600):
                    assert (3160 + source[b] * p) / 1000 <= t <= end
                    issued[b] = t
            else:
                assert r["kind"] == "8" and base in issued
                repairs[seq] += size
        elif event == "DECODE_DONE" and t <= end:
            assert base in issued and base not in decoded and t >= issued[base]
            decoded[base] = t
    assert len(issued) * 600 == int(row["issued"]) and len(decoded) * 600 == int(row["decoded"])
    assert sum(repairs.values()) == int(row["repair_frames"])
    assert len(changes) - 1 == int(row["switches"])
    times = []
    wide = 0
    for seq, x in limits.items():
        r = reports[seq]
        t = float(x["t"])
        word = int(r["bitmap"])
        last = int(r["chunk"])
        first = last & 511
        start = int(x["issued"]) // 600
        assert float(r["time_s"]) <= t + 1e-8 and first <= start
        wide += int(first >= 127)
        assert int(x["risk"]) == (word >> 22) & 3
        assert 0 <= int(x["limit"]) <= int(x["fit"]) <= ((word >> 18) & 7)
        assert start + int(x["fit"]) <= 1 + (round(t * 1000, 5) - 3160) // p
        pending = []
        if first < start:
            pending.append((int(seq) >> 3) & 1023)
            for i in range(2):
                deficit = (last >> (9 + 10 * i)) & 1023
                if deficit and ((word >> (9 * i)) & 511) < start:
                    pending.append(deficit)
        assert int(x["prefix"]) == repairs[seq] <= sum(pending)
        assert int(x["debt"]) == sum(pending) and int(x["pending"]) == len(pending)
        if int(x["fit"]) > int(x["limit"]):
            times.append(t)
    assert wide > 0
    bins = load(d, "service.csv")
    totals = [sum(int(b[key]) for b in bins) for key in ["source", "repair", "extra"]]
    assert sum(totals) * 2208 == int(row["sent_bytes"]) and totals[1] == int(row["repair_tx"])
    extra = 10 * len(issued)
    if int(row.get("mode", 0)) & (1 << 25):
        from coverage_guard.coding import parity

        extra += sum((parity(row["mode"], seq) - 8) * int(x["limit"]) for seq, x in limits.items())
    if "cut_source" in row and no_end(row):
        from horizon.accounting import reconcile

        reconcile(row, totals, extra, issued, limits, end)
    else:
        assert totals[0] == int(row["issued"]) and totals[2] == extra
    assert int(bins[-1]["tick"]) == int(float(row["last_tx_s"]) * 10)
    # Keep outages in the population. Failure of the 1 s service check
    # is a performance result, separate from integrity of the stream.
    stop = float(row["last_tx_s"])
    row.update(
        last_decode_s=max(decoded.values()),
        decode_gap_s=round(end - max(decoded.values()), 6),
        tail_blocks=sum(t > end - 1 for t in decoded.values()),
        tail_s=round(end - stop, 6),
        tail_ok=int(stop > end - 1),
        last_probe_s=last_probe,
        last_report_s=max(float(report["time_s"]) for report in reports.values()),
        probes_after_last_rx=sum(t > last_probe for t in probe_tx),
        deferred_tail=sum(
            float(x["t"]) > stop and int(x["fit"]) > 0 and int(x["limit"]) == 0
            for x in limits.values()
        ),
    )
    delays = sorted(1000 * t - 3160 - source[b] * p for b, t in decoded.items())
    assert delays[0] >= 0
    eligible = sum(3160 + b * p + 1000 <= round(end * 1000) for b in range(n))
    punctual = [
        t
        for b, t in decoded.items()
        if source[b] < eligible and 1000 * t <= 3160 + source[b] * p + 1000
    ]
    ontime = len(punctual)
    row.update(
        changed=len(times),
        high_index=wide,
        eligible=eligible,
        ontime=ontime,
        last_ontime_s=max(punctual, default=0.0),
        ontime_pct=round(100 * ontime / eligible, 6),
        median_ms=round(median(delays), 3),
        p95_ms=round(delays[ceil(0.95 * len(delays)) - 1], 3),
        retransmit_pct=round(220800 * totals[1] / int(row["sent_bytes"]), 6),
    )
    observations = []
    for i, bend in enumerate(bends, 1):
        a, z = bend["start"], bend["end"]
        service = [b for b in bins if round(a * 10) <= int(b["tick"]) < round(z * 10)]
        sent = sum(int(b["source"]) for b in service)
        count = sum(a <= t < z for t in decoded.values())
        assert sent > 0 and count > 0 and any(t >= z for t in issued.values())
        observations.append(
            dict(
                meta,
                turn=i,
                start=a,
                end=z,
                source_tx=sent,
                repair_tx=sum(int(b["repair"]) for b in service),
                decoded=count * 600,
                goodput_mbps=round(count * 600 * 2176 * 8 / (z - a) / 1e6, 6),
                switches=sum(a <= t < z for t, _ in changes[1:]),
                changed=sum(a <= t < z for t in times),
                changed_after=sum(z <= t < z + 8 for t in times),
            )
        )
    return observations
