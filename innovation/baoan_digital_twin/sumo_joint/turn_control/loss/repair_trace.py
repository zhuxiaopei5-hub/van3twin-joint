"""Trace the primary deficit in severe repair feedback, separately from scheduling."""

import sys
from collections import Counter

from trace_audit import directory, table
from verify_loss import export, read


def severe(row):
    rx = {}
    last = None
    for msg in table(directory(row) / "packets.csv"):
        seq = msg["seq"]
        if msg["event"] == "PC5_RX" and msg["kind"] == "3":
            rx[seq] = msg
        if msg["event"] != "WIRE_TX" or msg["kind"] != "8" or not int(msg["target"]):
            continue
        report = rx[seq]
        block = int(msg["chunk"]) // 600
        n = int(msg["target"])
        t = float(msg["time_s"])
        size = int(msg["bitmap"])
        missing = (
            (int(seq) >> 3) & 1023 if block == int(report["chunk"]) & 511 else None
        )
        if int(report["bitmap"]) & (1 << 27) and missing is not None:
            stalled = (
                last is not None
                and last[0:2] == (n, block)
                and last[2] == 320
                and last[3] is not None
                and 0.09 <= t - last[4] <= 0.35
                and missing + 3 >= last[3]
            )
            if stalled and row["arm"] == "stall":
                assert size <= 64
            yield {
                **{k: row[k] for k in ("arm", "run", "binary")},
                "station": n,
                "block": block,
                "time_s": t,
                "missing": missing,
                "frames": size,
                "stall": int(stalled),
            }
        last = n, block, size, missing, t


def check():
    ref = {
        (r["arm"], r["run"]): r
        for r in read("radio") + read("stall_test")
        if r["arm"] in ("loss", "paced", "stall")
    }
    assert len(ref) == 25
    observed = set()
    for event in read("radio_feedback"):
        k = event["arm"], event["run"]
        r = ref[k]
        assert r["binary"] == event["binary"]
        assert float(event["time_s"]) > float(r["deadline_s"]) - 6
        assert 0 < int(event["frames"]) <= 320 and 0 < int(event["missing"]) <= 600
        if event["stall"] == "1" and k[0] == "stall":
            assert int(event["frames"]) <= 64
        observed.add(k)
    assert observed == set(ref)


def run():
    rows = [
        x
        for x in read("radio") + read("stall_test")
        if x["arm"] in ("loss", "paced", "stall")
    ]
    data = [event for row in rows for event in severe(row)]
    export("radio_feedback", data, True)
    print(Counter((x["arm"], x["stall"]) for x in data))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    check()
