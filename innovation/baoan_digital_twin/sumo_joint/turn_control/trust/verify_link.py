"""Offline independent checks on run membership, deadlines, repairs and paired effects."""

import csv
import sys
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent / "results"
R3 = "R3_turn1"
ROUTES = [f"R{i}" for i in range(1, 7)]
BENDS = [f"R{i}_turn{j}" for i, j in [(1, 1), (3, 1), (4, 1), (4, 2), (5, 1), (6, 1), (6, 2)]]
PRIMARY = ["GUARD", "RSSI", "LINK63"]
METRICS = [
    "turn_decoded",
    "decoded_pct",
    "goodput_mbps",
    "repair_tx",
    "sent_bytes",
    "switches",
    "probes",
    "complete",
]


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def report(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in row.items()} for row in rows], name


def checked(name, seeds, cases, methods):
    data = read(name)
    expect = {(c, str(i), m) for c in cases for i in seeds for m in methods}
    for r in data:
        expect.remove((r["case"], r["run"], r["method"]))
        n = int(r["decoded"])
        t = float(r["deadline_s"])
        assert n <= int(r["unique"]) <= int(r["issued"]) <= 65536 and int(r["complete"]) == (
            n == 65536
        )
        assert abs(n / 65536 * 100 - float(r["decoded_pct"])) < 1e-6
        assert abs(n * 2176 * 8 / (t - 3.16) / 1e6 - float(r["goodput_mbps"])) < 1e-6
        assert float(r["last_tx_s"]) < t and 0 < int(r["sent_bytes"]) <= 150000000
        assert int(r["sent_bytes"]) % 2208 == 0 and int(r["sites"].count("-")) == int(r["switches"])
        if "repair_tx" in r:
            assert 0 <= int(r["repair_tx"]) <= int(r["repair_frames"])
            assert 2208 * int(r["repair_tx"]) <= int(r["sent_bytes"])
        if r["case"] in BENDS:
            assert t == 22.5 and 0 < int(r["turn_decoded"]) <= n and int(r["turn_reports"]) > 0
        assert len(bytes.fromhex(r["packet_sha256"])) == 32
    assert not expect
    return data


def avg(data, key):
    return mean(float(r[key]) for r in data)


def group(label, rows, methods, stats, pairs):
    sets = {}
    for k in methods:
        a = [r for r in rows if r["method"] == k]
        sets[k] = {(r["case"], r["run"]): r for r in a}
        z = {"group": label, "method": k, "n": len(a)}
        for key in METRICS:
            z[key] = round(avg(a, key), 6) if a[0][key] else ""
        z["repair_share_pct"] = round(avg(a, "repair_tx") * 220800 / avg(a, "sent_bytes"), 5)
        z["efficiency_pct"] = round(avg(a, "decoded") * 217600 / avg(a, "sent_bytes"), 5)
        stats.append(z)
    new = sets["LINK63"]
    for k, base in sets.items():
        if k == "LINK63":
            continue
        assert new.keys() == base.keys()
        for key in METRICS[:4]:
            if not rows[0][key]:
                continue
            dif = [float(new[j][key]) - float(base[j][key]) for j in new]
            improve = [-d if key == "repair_tx" else d for d in dif]
            pairs.append(
                {
                    "group": label,
                    "control": k,
                    "metric": key,
                    "delta": round(mean(dif), 6),
                    "better": sum(d > 0 for d in improve),
                    "tied": improve.count(0),
                    "worse": sum(d < 0 for d in improve),
                }
            )


def main(write):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    stats = []
    pairs = []
    pilot = checked(
        "pilot", range(161, 166), [R3], PRIMARY + ["LINK15", "LINK31", "LINK95", "LINK127"]
    )
    dev = checked("dev", range(161, 166), [R3], PRIMARY)
    for r in dev:
        assert {k: v for k, v in r.items() if k != "repair_tx"} in pilot
    confirm = checked("confirm", range(171, 181), [R3], PRIMARY)
    abl = checked("ablation", range(171, 181), [R3], ["LINK23", "LINK47"])
    for name, rows in [("dev", dev), ("confirm", confirm)]:
        candidate = [r for r in rows if r["method"] == "LINK63"]
        for k in ("RSSI", "GUARD"):
            base = [r for r in rows if r["method"] == k]
            assert avg(candidate, "turn_decoded") > avg(base, "turn_decoded")
            assert avg(candidate, "decoded") > avg(base, "decoded")
            assert avg(candidate, "repair_tx") < avg(base, "repair_tx")
            assert avg(candidate, "complete") >= avg(base, "complete")
        group(name, rows, PRIMARY, stats, pairs)
    group("ablation", confirm + abl, ["GUARD", "LINK23", "LINK47", "LINK63"], stats, pairs)
    methods = ["DIST", "RSSI", "EKF", "GUARD", "LINK63"]
    data = checked("full", range(181, 186), ROUTES + BENDS, methods)
    for label, keys in [("route", ROUTES), ("turn", BENDS), *((c, [c]) for c in ROUTES + BENDS)]:
        group(label, [r for r in data if r["case"] in keys], methods, stats, pairs)
    audit = read("trust_audit")
    allrows = [r for r in dev + confirm + data if r["method"] == "LINK63"]
    assert len({r["binary"] for r in allrows}) == 1
    assert len(audit) == len(allrows) == 80
    assert {(r["case"], r["run"]) for r in audit} == {(r["case"], r["run"]) for r in allrows}
    for r in audit:
        assert 0 <= int(r["veto_high_prior"]) <= int(r["discounted"]) <= int(r["active"])
    report("summary", stats, write)
    report("paired", pairs, write)
    print("PASS: R3 development, confirmation and 325 full-study records")
    for row in stats:
        if row["group"] in ["confirm", "turn", "route", R3]:
            print(*list(row.values())[:9])


if __name__ == "__main__":
    main("--write" in sys.argv)
