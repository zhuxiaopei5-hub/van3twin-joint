"""Independent accounting of deferred grants and unchanged station choices."""

from collections import Counter

from check_refill import NEW, OUT, read
from continuous.stream_audit import load
from decision import replay
from effects import directory
from summary import save
from turn_build import sha


def trace(row):
    d = directory(row)
    assert (
        sha(d / "action.csv") == row["actions"]
        and sha(d / "packets.csv") == row["packet_sha256"]
    )
    actions = load(d, "action.csv")
    audit = replay(row, d, actions)
    schedule = load(d, "packets.csv")
    exits = {x["seq"]: x for x in load(d, "exit.csv")}
    reports = {}
    station = 0
    newest = 0
    free = 0.0
    ages = []
    used = set()
    tally = Counter()
    for x in schedule:
        now = float(x["time_s"])
        seq = int(x["seq"])
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[seq] = x
            newest = max(newest, seq)
        if x["event"] != "WIRE_TX" or int(x["target"]) == 0:
            continue
        report = reports[seq]
        target = int(x["target"])
        assert (
            target == (int(report["target"]) & 7) == int(actions[seq // 8192]["site"])
        )
        if x["kind"] == "8":
            station = target
            continue
        assert x["kind"] == "5" and seq not in used
        used.add(seq)
        delay = now - float(report["time_s"])
        word = int(report["bitmap"])
        count = int(x["bitmap"]) // 600
        assert 0 < count <= ((word >> 18) & 7) and now + 1e-7 >= free
        grant = exits[x["seq"]]
        assert count == int(grant["limit"]) and int(grant["issued"]) == int(x["chunk"])
        prefix = int(grant["prefix"])
        release = 3.16 + int(row["period_ms"]) / 1000 * (int(x["chunk"]) // 600)
        assert now + 1e-7 >= release + (count - 1) * int(row["period_ms"]) / 1000
        delayed = delay > 1e-6
        if delayed:
            assert prefix == 0 and float(report["time_s"]) < free
            assert abs(now - max(free, release) - 1e-7) < 1e-8
            age = now - float(report["send_time_s"])
            assert 0 < age < 0.100001 and 0 < delay < 0.095001
            assert station == target and seq == newest
            assert count <= ((word >> 24) & 7)
            assert (int(report["chunk"]) & 511) + 1 >= int(x["chunk"]) // 600
            ages.append(age)
            tally[count] += 1
        station = target
        pace = 610 if delayed else 612
        free = now + 0.012 + (prefix + pace * count) * 243.734286969e-6
    assert len(ages) == int(row["refills"]) and len(used) == int(row["grants"])
    return audit, [x["site"] for x in actions], tally, ages


def inspect(rows, candidate=NEW):
    net = {(r["case"], r["period_ms"], r["run"]): r for r in rows if r["arm"] == "net"}
    summary = []
    for row in rows:
        if row["arm"] != candidate:
            continue
        key = row["case"], row["period_ms"], row["run"]
        before = net.pop(key)
        audit, sites, counts, age = trace(row)
        base, original, _, _ = trace(before)
        assert sites == original and base == audit
        summary.append(
            {
                "case": key[0],
                "period_ms": key[1],
                "run": key[2],
                "actions": row["actions"],
                "net_actions": before["actions"],
                **audit,
                "different_sites": sum(x != y for x, y in zip(sites, original)),
                "refills": len(age),
                "single": counts[1],
                "multi": len(age) - counts[1],
                "blocks": sum(k * v for k, v in counts.items()),
                "max_age_ms": round(max(age, default=0) * 1000, 6),
            }
        )
    assert not net
    return summary


def sensitivity():
    rows = read("validation") + read("ablation") + read("routes") + read("sensitivity")
    save(OUT / "sensitivity_audit.csv", inspect(rows, "paced"))


if __name__ == "__main__":
    save(OUT / "audit.csv", inspect(read("validation") + read("routes")))
    sensitivity()
