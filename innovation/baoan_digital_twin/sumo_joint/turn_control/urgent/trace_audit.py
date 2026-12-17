"""Independently audit service windows, first policy changes and R2 traces."""

import csv
import hashlib
import itertools
import json
import sys
from pathlib import Path

from verify_urgent import export, validated

LOCAL = Path(__file__).resolve().parents[2] / "local/turn"


def directory(r):
    return (
        LOCAL
        / r["binary"][:16]
        / r["period_ms"]
        / r["run"]
        / r["case"]
        / r["arm"]
        / r["method"]
    )


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def audit_one(r, phase, example):
    d = directory(r)
    manifest = json.loads((d / "manifest.json").read_text())
    assert r["binary"] == manifest["binary"]
    for name, digest in manifest["outputs"].items():
        assert hashlib.sha256((d / name).read_bytes()).hexdigest() == digest, (d, name)
    stop = float(r["deadline_s"])
    edge = stop - 3
    packets = table(d / "packets.csv")
    dec = [
        float(x["time_s"])
        for x in packets
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= stop
    ]
    assert len(dec) * 600 == int(r["decoded"]) and dec == sorted(dec)
    clocks = [3.16, *dec, stop]
    gaps = [(b - a, a, b) for a, b in itertools.pairwise(clocks)]
    duration, lft, rgt = max(gaps)
    assert round(duration, 6) == float(r["max_gap_s"])
    terminal = max(x for x in gaps if x[2] > edge)
    assert abs(terminal[0] - float(r["end_gap_s"])) < 1e-6
    assert terminal[1:] == (float(r["gap_left"]), float(r["gap_right"]))
    assert sum(t >= edge for t in dec) == int(r["end_blocks"])
    assert sum(t > stop - 1 for t in dec) == int(r["tail_blocks"])
    head = hashlib.sha256()
    for x in packets:
        if float(x["time_s"]) < edge:
            head.update(repr(tuple(x.values())).encode())
    reports = [
        x
        for x in packets
        if x["event"] == "PC5_RX"
        and x["kind"] == "3"
        and edge <= float(x["time_s"]) < stop
    ]
    wires = [
        x
        for x in packets
        if x["event"] == "WIRE_TX"
        and int(x["target"]) > 0
        and float(x["time_s"]) >= edge
    ]
    new = {x["seq"] for x in wires if x["kind"] == "5"}
    repair = {x["seq"] for x in wires if x["kind"] == "8"}
    before = directory({**r, "arm": "recover", "method": "COST226495"})
    actions = table(d / "action.csv")
    decisions = table(d / "decisions.csv")
    prior = table(before / "action.csv")
    ticks = [float(x["time"]) for x in actions]
    changes = [t for t, x, y in zip(ticks, actions, prior, strict=True) if x != y]
    if r["arm"] in ("urgent", "escape", "service"):
        assert all(t >= edge for t in changes)
    if (
        r["case"] == "R2"
        and phase == "pilot"
        and r["period_ms"] == "150"
        and r["arm"] in ("rssi", "recover", "urgent", "extended")
    ):
        for x in packets:
            t = float(x["time_s"])
            if not edge <= t < stop:
                continue
            if x["event"] == "DECODE_DONE":
                event = "decode"
            elif x["event"] == "WIRE_TX" and int(x["target"]) > 0:
                event = "grant" if x["kind"] == "5" else "repair"
            else:
                continue
            example.append(
                {
                    "arm": r["arm"],
                    "t": t,
                    "event": event,
                    "site": x["target"] if event != "decode" else "",
                    "frame": x["chunk"],
                    "frames": 600 if event == "decode" else x["bitmap"],
                }
            )
    # Shared tape snapshots are taken before the new requests, never after.
    tape = [x.split() for x in (d / "common.txt").read_text().splitlines()]
    for t, obs in zip(ticks, tape, strict=True):
        assert abs(float(obs[0]) - t) < 1e-7 and all(
            float(v) <= t + 1e-7 for v in obs[2::2]
        )
    tail = [
        (x, y, z)
        for t, x, y, z in zip(ticks, actions, decisions, tape, strict=True)
        if t >= edge
    ]
    # A missing usable reading is a measurement gap, not proof that
    # every physical link is down. Count distinct 100 ms decision ticks.
    peak = [
        (t, x, z)
        for t, x, z in zip(ticks, actions, tape, strict=True)
        if lft <= t < rgt
    ]
    counts = [
        sum(
            t - float(z[2 * i]) < 0.35 and float(z[2 * i + 1]) > -85
            for i in range(1, 6)
        )
        for t, _, z in peak
    ]
    peak_events = [x for x in packets if lft <= float(x["time_s"]) < rgt]
    assert len(tail) == 30
    if r["case"] == "R2":
        assert all(int(x["now"]) == 0 and int(x["future"]) == 0 for x, _, _ in tail)
    return {
        "phase": phase,
        **{k: r[k] for k in ("case", "period_ms", "run", "arm")},
        "before_sha": head.hexdigest(),
        "max_start": lft,
        "max_end": rgt,
        "peak_ticks": len(peak),
        "peak_no_measurement": counts.count(0),
        "peak_one_candidate": counts.count(1),
        "peak_multiple": sum(n >= 2 for n in counts),
        "peak_shadow": sum(int(x["now"]) != 0 for _, x, _ in peak),
        "peak_zero_limit_with_candidate": sum(
            n > 0 and int(x["limit"]) == 0
            for n, (_, x, _) in zip(counts, peak, strict=True)
        ),
        "peak_reports": sum(
            x["event"] == "PC5_RX" and x["kind"] == "3" for x in peak_events
        ),
        "peak_probe_tx": sum(x["event"] == "PROBE_TX" for x in peak_events),
        "peak_repair_authorized": sum(
            int(x["bitmap"])
            for x in peak_events
            if x["event"] == "WIRE_TX" and int(x["target"]) and x["kind"] == "8"
        ),
        "peak_new_authorized": sum(
            int(x["bitmap"]) // 600
            for x in peak_events
            if x["event"] == "WIRE_TX" and int(x["target"]) and x["kind"] == "5"
        ),
        "end_start": terminal[1],
        "end_finish": terminal[2],
        "reports": len(reports),
        "mixed_grants": len(new & repair),
        "new_grants": len(new),
        "repair_grants": len(repair),
        "first_ap5": next((x["time_s"] for x in wires if x["target"] == "5"), "")
        if r["case"] == "R2"
        else "",
        "zero_limits": sum(
            int(x["limit"]) == 0 and int(x["site"]) != 0 for x, _, _ in tail
        ),
        "site_changes": sum(x["site"] != y["site"] for x, y in zip(actions, prior)),
        "first_changed": min(changes, default=""),
        "earlier_changes": sum(t < edge for t in changes),
        "ap5_advantage": sum(
            x["site"] == "4"
            and float(x["time"]) - float(z[8]) < 0.15
            and float(z[9]) >= float(y["rssi"]) + 0.45
            for x, y, z in tail
        )
        if r["case"] == "R2"
        else "",
    }


def coverage(rows):
    """Retrospective all-site gain. Not available to the policy."""
    samples = []
    for name in ("R2", "R3", "R4"):
        r = next(
            x
            for x in rows
            if x["case"] == name
            and x["run"] == "451"
            and x["period_ms"] == "200"
            and x["arm"] == "extended"
        )
        d = directory(r)
        source = LOCAL.parent / "net_gain" / name / "channels.csv"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == r["channel"]
        gain = {
            (round(10 * float(x["time_s"])), int(x["tx"])): float(x["gain_db"])
            for x in table(source)
            if x["rx"] == "0" and int(x["tx"]) >= 2
        }
        for line, action in zip(
            (d / "common.txt").read_text().splitlines(),
            table(d / "action.csv"),
            strict=True,
        ):
            obs = line.split()
            t = float(obs[0])
            j = int(10 * t)
            values = {i: gain[j, i] for i in range(2, 7)}
            received = {
                i
                for i in values
                if t - float(obs[2 * i - 2]) < 0.35 and float(obs[2 * i - 1]) > -85
            }
            samples.append(
                {
                    "case": name,
                    "pose_s": j / 10,
                    "decision_s": round(t, 2),
                    "mask": obs[1],
                    "chosen": action["site"],
                    "limit": action["limit"],
                    "available": "-".join(map(str, sorted(received))),
                    "strongest_by_gain": max(values, key=values.get),
                    **{"gain_db_" + str(k): round(v, 3) for k, v in values.items()},
                }
            )
    export("radio_snapshot", samples, True)


def audit(phases):
    rows = []
    example = []
    for phase in phases:
        data = validated(phase)
        if phase == "routes":
            coverage(data)
        for r in data:
            rows.append(audit_one(r, phase, example))
        print(phase, "verified", len(rows), flush=True)
    verify_prefix(rows)
    export("r2_events", example, True)
    export("intervals", rows, True)


def verify_prefix(rows):
    prefixes = {}
    for x in rows:
        if x["arm"] in ("recover", "urgent", "escape", "service"):
            key = x["phase"], x["case"], x["period_ms"], x["run"]
            assert prefixes.setdefault(key, x["before_sha"]) == x["before_sha"], (
                key,
                x["arm"],
            )


if __name__ == "__main__":
    audit(["pilot", "validation"] + ([] if "--focus" in sys.argv else ["routes"]))
