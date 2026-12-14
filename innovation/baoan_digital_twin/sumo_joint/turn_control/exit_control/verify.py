"""Portable audit of paired comparisons. No simulator or third-party packages needed."""

import csv
import itertools
import sys
from collections import defaultdict
from statistics import mean

from design import CANDIDATE, OUT, checked, plans, read
from stability.metrics import BENDS, CASES, LATCH, R3, ROUTES, avg, gate


def report(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in row.items()} for row in rows], name


def audit(data):
    rows = [(name, r) for name, records in data.items() for r in records]
    assert len({r["binary"] for name, r in rows if r["method"].startswith("EXIT")}) == 1
    # A disabled policy still sends the risk code, so hashes can differ.
    for old, new in [("recheck", "pilot"), ("confirm", "ablation")]:
        prev = {(r["run"], r["method"]): r for r in data[old] if r["case"] == R3}
        for r in data[new]:
            if r["method"] == CANDIDATE:
                assert prev[r["run"], CANDIDATE] == r
            if r["method"] == "EXIT0":
                base = prev[r["run"], LATCH]
                for k in r:
                    if k not in ("method", "packet_sha256", "binary"):
                        assert r[k] == base[k], (k, r, base)
    evidence = read("evidence")
    assert len(evidence) == len(rows)
    blocks = defaultdict(list)
    for b in read("r3_blocks"):
        blocks[b["study"], b["run"], b["method"]].append(b)
    phases = []
    for (name, r), e in zip(rows, evidence):
        assert e["study"] == name and all(
            r[k] == e[k] for k in ["case", "run", "method", "packet_sha256"]
        )
        t = list(map(float, e["times"].split("|")))
        sites = r["sites"].split("-")
        assert len(t) == len(sites) and t == sorted(t) and t[-1] < float(r["deadline_s"])
        assert all(a != b for a, b in itertools.pairwise(sites))
        r["returns"] = sum(
            sites[i - 2] == sites[i] and t[i] - t[i - 1] <= 1.2 for i in range(2, len(t))
        )
        for k in ["changed", "deferred", "budget_cut"]:
            r[k] = e[k]
        if r["method"].startswith("EXIT"):
            assert 0 <= int(e["deferred"]) <= int(e["changed"]) <= int(r["decisions"])
            assert 0 <= int(e["budget_cut"]) <= int(e["changed"])
        if r["case"] != R3 or name == "pilot":
            continue
        items = blocks.pop((name, r["run"], r["method"]))
        assert [int(b["block"]) for b in items] == list(range((int(r["issued"]) + 599) // 600))
        assert all(
            int(b["decoded"]) in [0, 1]
            and 2 <= int(b["ap"]) <= 6
            and 1 <= int(b["grant_blocks"]) <= 7
            and float(b["first_s"]) < 22.5
            for b in items
        )
        assert sum(
            int(b["decoded"]) * min(600, 65536 - int(b["block"]) * 600) for b in items
        ) == int(r["decoded"])
        values = {k: sum(int(b[k]) for b in items) for k in ["before", "inside", "after"]}
        assert sum(values.values()) == int(r["repair_frames"])
        phases.append(
            dict(
                study=name,
                run=r["run"],
                method=r["method"],
                **values,
                actual=int(r["repair_tx"]),
                after_from_seven=sum(int(b["after"]) for b in items if b["grant_blocks"] == "7"),
                after_not_decoded=sum(int(b["after"]) for b in items if b["decoded"] == "0"),
            )
        )
    assert not blocks
    return phases


def summarize(group, rows, methods, stats, pairs):
    sets = {}
    fields = [
        "turn_decoded",
        "decoded_pct",
        "goodput_mbps",
        "switches",
        "returns",
        "repair_tx",
        "sent_bytes",
        "complete",
        "issued",
        "changed",
        "deferred",
        "budget_cut",
    ]
    for k in methods:
        sub = [r for r in rows if r["method"] == k]
        sets[k] = {(r["case"], r["run"]): r for r in sub}
        rec = {"group": group, "method": k, "n": len(sub)}
        for f in fields:
            rec[f] = round(avg(sub, f), 6) if sub[0][f] != "" else ""
        rec["repair_share_pct"] = round(220800 * avg(sub, "repair_tx") / avg(sub, "sent_bytes"), 6)
        rec["efficiency_pct"] = round(217600 * avg(sub, "decoded") / avg(sub, "sent_bytes"), 6)
        stats.append(rec)
    main = sets[CANDIDATE]
    for method, control in sets.items():
        if method == CANDIDATE:
            continue
        assert main.keys() == control.keys()
        for f in fields[:8]:
            if rows[0][f] == "":
                continue
            delta = [float(main[i][f]) - float(control[i][f]) for i in main]
            direction = -1 if f in ["switches", "returns", "repair_tx", "sent_bytes"] else 1
            pairs.append(
                {
                    "group": group,
                    "control": method,
                    "metric": f,
                    "delta": round(mean(delta), 6),
                    "better": sum(direction * d > 0 for d in delta),
                    "tie": delta.count(0),
                    "worse": sum(direction * d < 0 for d in delta),
                }
            )


def main(write):
    data = {k: checked(k) for k in plans()}
    # Re-test the original criteria on the four matched windows of the holdout.
    focus = [r for r in data["full"] if r["case"] in CASES]
    gate(focus, focus=True, candidate=CANDIDATE)
    phases = audit(data)
    stats = []
    pairs = []
    for name, rows in data.items():
        labels, _, methods = plans()[name]
        if name == "full":
            for label, cases in [
                ("routes", ROUTES),
                ("turns", BENDS),
                ("focus", CASES),
                ("distinct", [c for c in BENDS if c not in ["R5_turn1", "R6_turn1"]]),
            ]:
                summarize(label, [r for r in rows if r["case"] in cases], methods, stats, pairs)
        else:
            summarize(name, rows, methods, stats, pairs)
        if len(labels) > 1:
            for c in labels:
                summarize(
                    name + "_" + c, [r for r in rows if r["case"] == c], methods, stats, pairs
                )
    report("phases", phases, write)
    report("summary", stats, write)
    report("paired", pairs, write)
    print("PASS", [(k, len(rows)) for k, rows in data.items()])
    for s in stats:
        if s["group"] in ["full_R3_turn1", "turns", "routes"] and s["method"] in [
            CANDIDATE,
            "LINK63",
            LATCH,
            "RSSI",
        ]:
            print(*list(s.values())[:10])


if __name__ == "__main__":
    main("--write" in sys.argv)
