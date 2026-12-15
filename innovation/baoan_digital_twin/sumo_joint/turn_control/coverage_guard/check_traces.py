"""Audit wire traces against signalled grants, billing and causal queue admission."""

import hashlib
import json
import sys
from collections import Counter
from itertools import pairwise

from coverage_guard.coding import ADAPT, parity
from horizon.accounting import no_end
from trace_audit import directory, table
from verify_coverage import export, validated


def audit(r, phase):
    d = directory(r)
    meta = json.loads((d / "manifest.json").read_text())
    assert meta["binary"] == r["binary"]
    for name, h in meta["outputs"].items():
        assert hashlib.sha256((d / name).read_bytes()).hexdigest() == h, (d, name)
    packets = table(d / "packets.csv")
    actions = table(d / "action.csv")
    decisions = table(d / "decisions.csv")
    tx = [x for x in packets if x["event"] == "PC5_TX" and x["kind"] == "3"]
    assert len(tx) <= len(actions) == len(decisions)
    reports = {f["seq"]: (a, f) for a, f in zip(actions, decisions)}
    assert len(reports) == len(decisions)
    mode = int(r["mode"])
    for x in tx:
        a, f = reports[x["seq"]]
        assert x["seq"] == f["seq"] and x["packet_bytes"] == "32"
        assert (int(x["target"]) & 7) == int(a["site"]) == int(f["site"])
        assert (int(x["bitmap"]) >> 18) & 7 == int(a["limit"])
        if mode & ADAPT:
            assert int(x["seq"]) >> 15 == int(f["tick"])
            parity(mode, x["seq"])
    rx = {
        x["seq"]: float(x["time_s"])
        for x in packets
        if x["event"] == "PC5_RX" and x["kind"] == "3"
    }
    tier = []
    count = 0
    batches = Counter()
    severe = {x["seq"] for x in tx if mode & ADAPT and int(x["bitmap"]) & (1 << 27)}
    for seq in severe:
        a, f = reports[seq]
        assert float(f["rssi"]) <= -68.199
        if no_end(r):
            assert int(r.get("revision", 1)) in (2, 3, 4, 5, 6)
            now=float(f["t"])
            prior=max((float(e["time_s"]) for e in packets if e["event"]=="DECODE_DONE" and float(e["time_s"])<now),default=3.16)
            assert now-prior>=.45-1e-7
        else:
            assert float(r["deadline_s"]) - float(f["t"]) <= 6
        assert float(f["t"]) - float(f["probe_time"]) <= 0.3001
    for x in packets:
        if x["event"] == "PROBE_TX":
            assert x["packet_bytes"] == "48"
        if x["event"] != "WIRE_TX" or not int(x["target"]):
            continue
        assert rx[x["seq"]] <= float(x["time_s"])
        if x["kind"] == "5":
            assert int(x["bitmap"]) % 600 == 0
            tier.extend([parity(mode, x["seq"])] * (int(x["bitmap"]) // 600))
        elif x["kind"] == "8":
            assert 0 < int(x["bitmap"]) <= 320
            count += int(x["bitmap"])
            batches[x["seq"]] += int(x["bitmap"])
            assert batches[x["seq"]] <= 320
    for k in (8, 32, 64):
        assert tier.count(k) == int(r["tier" + str(k)])
    bins = table(d / "service.csv")
    radio = no_end(r) and "cut_extra" in r
    cut_source = int(r["cut_source"]) if radio else 0
    cut_extra = int(r["cut_extra"]) if radio else 0
    assert sum(int(x["extra"]) for x in bins) + cut_extra == sum(tier) + 2 * len(tier)
    assert sum(int(x["repair"]) for x in bins) == int(r["repair_tx"])
    assert int(r["repair_tx"]) <= count == int(r["repair_frames"])
    if not radio:
        assert int(r["repair_tx"]) == count
    assert sum(int(x["source"]) for x in bins) + cut_source == 600 * len(tier) == int(r["issued"])
    p = int(r["period_ms"])
    admissions = table(d / "admission.csv")
    assert len(admissions) == len(tier) == len({x["source"] for x in admissions})
    start, stop = {"R3": (44, 47), "R4": (66, 71.6)}.get(
        r["case"], (3.16, float(r["deadline_s"]))
    )
    admitted = {}
    for x in admissions:
        t = float(x["time_s"])
        assert t * 1000 + 1e-6 >= 3160 + p * int(x["source"])
        admitted[x["source"]] = t
    end = float(r["deadline_s"])
    dec = [
        float(x["time_s"])
        for x in packets
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= end
    ]
    gap, left, right = max(
        (b - a, a, b) for a, b in pairwise([3.16, *dec, end]) if a < stop and b > start
    )
    assert round(gap, 6) == float(r["critical_gap_s"])
    assert sum(start <= t < stop for t in dec) == int(r["critical_blocks"])
    return dict(
        phase=phase,
        **{k: r[k] for k in ("case", "period_ms", "run", "arm")},
        issued=len(tier),
        repair=count,
        urgent_batches=len(severe.intersection(batches)),
        urgent_frames=sum(batches[k] for k in severe),
        max_batch=max(batches.values(), default=0),
        extra=sum(tier) + 2 * len(tier),
        gap_from=left,
        gap_to=right,
        pre_granted=sum(start - 2 <= t < start for t in admitted.values()),
    ), admitted


def run(phase):
    results = []
    ref = {}
    for r in sorted(validated(phase), key=lambda r: r["arm"] != "extended"):
        row, issued = audit(r, phase)
        key = r["case"], r["period_ms"], r["run"]
        if r["arm"] == "extended":
            ref[key] = issued
        cut = {"R3": 44, "R4": 66}.get(r["case"])
        common = [
            ref[key][s] - t
            for s, t in issued.items()
            if s in ref[key] and cut and cut - 2 <= t < cut
        ]
        row.update(
            matched_pre=len(common),
            earlier_100ms=sum(x >= 0.099999 for x in common),
            later_100ms=sum(x <= -0.099999 for x in common),
        )
        results.append(row)
    export(phase + "_audit", results, True)
    print("verified traces", phase, len(results))


if __name__ == "__main__":
    for phase in sys.argv[1:]:
        run(phase)
