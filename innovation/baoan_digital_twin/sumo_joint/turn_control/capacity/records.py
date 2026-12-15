"""Separate grant events from withheld decoder outcomes. Retain literal CSV times."""

import hashlib

from trace_audit import directory, table
from verify_capacity import export, matched
from verify_due import key


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def clocks_for(rows, arm):
    from replay_loss import inputs

    clocks = []
    for r in rows:
        if r["arm"] != arm:
            continue
        root = directory(r)
        assert (
            hashlib.sha256((root / "packets.csv").read_bytes()).hexdigest()
            == r["packet_sha256"]
        )
        g, d = inputs(r)
        adm = table(root / "admission.csv")
        events = table(root / "packets.csv")
        times = [
            f"{int(e['chunk']) // 600}:{e['time_s']}"
            for e in events
            if e["event"] == "DECODE_DONE"
            and float(e["time_s"]) <= float(r["deadline_s"])
        ]
        # Keep the nominal completion clock per slot to avoid reconstructing
        # simulator-specific prefix and parity from rounded batch durations.
        words = [
            f"{adm[j]['time_s']}:{f}:{w}:{k}:{cost}"
            for j, (_, f, w, k, cost) in enumerate(g)
        ]
        row = {
            **{
                k: r[k] for k in ("case", "period_ms", "run", "binary", "packet_sha256")
            },
            "grants": " ".join(words),
            "decode": " ".join(times),
        }
        assert unpack(row, r) == (g, d)
        clocks.append(row)
    return clocks


def extract(phase):
    import window_loss

    export(phase + "_clocks", clocks_for(matched(phase), "loss"), True)
    window_loss.generate(phase, matched, export, "loss", "capacity")


def unpack(row, r):
    assert key(row) == key(r) and all(
        row[k] == r[k] for k in ("binary", "packet_sha256")
    )
    slots = []
    for item in row["grants"].split():
        t, nom, w, k, cost = item.split(":")
        k = int(k)
        word = int(w)
        assert k >= 0 and (
            not k
            or (
                slots
                and (float(t) * 1000, word, k - 1)
                == (slots[-1][0], slots[-1][2], slots[-1][3])
            )
        )
        assert 0 <= word < 2**32 and float(nom) > float(t) * 1000
        slots.append((float(t) * 1000, float(nom), word, k, float(cost)))
    pairs = [
        (t, str(int(i) * 600))
        for i, t in (item.split(":") for item in row["decode"].split())
    ]
    assert digest(str(pairs)) == r["decode_clock"]
    dec = {int(i) // 600: float(t) * 1000 for t, i in pairs}
    assert len(pairs) == len(dec) and len(dec) * 600 == int(r["decoded"])
    assert len(slots) * 600 == int(r["issued"])
    assert all(
        0 <= j < len(slots) and slots[j][0] <= t <= float(r["deadline_s"]) * 1000
        for j, t in dec.items()
    )
    return slots, dec


def check_order(row, order, r):
    p = int(row["period_ms"])
    lines = ["time_s,transport,source,released\n"]
    for j, (item, i) in enumerate(zip(row["grants"].split(), order, strict=True)):
        time = item.split(":")[0]
        count = 1 + int((round(float(time) * 1000, 5) - 3160) // p)
        assert 0 <= i < count
        lines.append(f"{time},{j},{i},{count}\n")
    assert digest("".join(lines)) == r["admission"], key(r)
