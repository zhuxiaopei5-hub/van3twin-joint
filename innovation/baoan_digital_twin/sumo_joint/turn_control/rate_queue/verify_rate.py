"""Verify paired inputs, resource limits, delivery outcomes and admission timing."""

import csv
import sys
from statistics import mean

from rate_config import ARMS, OUT, STAGES
from verify_coverage import validate_runs
from verify_due import FIELDS, key
from verify_net import aggregate


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def export(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in x.items()} for x in rows], name


def matched(phase):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    scenes, seeds, arms = STAGES[phase]
    rows = validate_runs(read(phase), scenes, seeds, arms, ARMS)
    for x in rows:
        assert int(x["max_behind_ms"]) <= 3000
    return rows


def evaluate(rows, candidate="rate", baseline="age"):
    checks = []
    for p, floor, cap in [("150", 30, 9800), ("200", 58, 5100)]:

        def score(a, k, p=p):
            return mean(
                float(x[k]) for x in rows if x["arm"] == a and x["period_ms"] == p
            )

        values = {}
        for field in (
            "ontime_pct",
            "p95_ms",
            "goodput_mbps",
            "repair_tx",
            "switches",
            "max_gap_s",
        ):
            values[field] = score(candidate, field) - score(baseline, field)
        tests = {
            "ontime": score(candidate, "ontime_pct") >= floor,
            "delay": score(candidate, "p95_ms") <= cap,
            "paired_ontime": values["ontime_pct"] > 0
            if p == "150"
            else values["ontime_pct"] >= 0,
            "paired_delay": values["p95_ms"] < 0,
            "goodput": values["goodput_mbps"] >= 0,
            "repair": values["repair_tx"] <= 0,
            "switches": values["switches"] <= 0,
            "gap": values["max_gap_s"] <= 0,
        }
        checks.append(
            {
                "period_ms": p,
                **{k: round(v, 6) for k, v in values.items()},
                "failed": " ".join(k for k, v in tests.items() if not v),
                "passed": int(all(tests.values())),
            }
        )
    return checks


def validate_audit(phase, rows, reader=None, candidate="rate", baseline="age"):
    ref = {(key(r), r["arm"]): r for r in rows}
    base = {key(r): int(r["ontime"]) for r in rows if r["arm"] == baseline}
    stats = (reader or read)(phase + "_audit")
    for a in stats:
        r = ref.pop((key(a), a["arm"]))
        assert a["binary"] == r["binary"]
        assert (
            int(a["ok"])
            == int(r["ontime"])
            == base[key(a)] + int(a["rescued"]) - int(a["displaced"])
        )
        assert int(a["unissued"]) == int(r["unissued_eligible"])
        assert sum(
            int(a[k])
            for k in (
                "ok",
                "expired_at_admit",
                "late_in_flight",
                "unissued",
                "undecoded",
            )
        ) == int(r["eligible"])
        assert (
            int(a["fast"]) + int(a["slow"]) + int(a["normal"]) == int(r["grants"]) - 1
        )
        assert 0 <= int(a["shortened"]) <= int(a["fast"])
        if r["arm"] not in ("instant", "rate", candidate):
            assert int(a["fast"]) == int(a["slow"]) == 0
        assert float(a["worst_ms"]) >= float(r["p95_ms"])
        assert float(a["issued_mbps"]) >= float(r["goodput_mbps"])
    assert not ref
    assert any(
        int(a["shortened"])
        for a in stats
        if a["arm"] == candidate and a["period_ms"] == "150"
    )
    assert any(
        int(a["slow"])
        for a in stats
        if a["arm"] == candidate and a["period_ms"] == "150"
    )


def gate():
    rows = matched("focus")
    validate_audit("focus", rows)
    checks = evaluate(rows)
    for x in checks:
        print("focus", x, flush=True)
    if not all(x["passed"] for x in checks):
        raise ValueError("Focus validation failed")
    return rows[0]["binary"]


def report(write):
    binary = gate()
    for phase, (scenes, _, arms) in STAGES.items():
        rows = matched(phase)
        assert rows[0]["binary"] == binary
        validate_audit(phase, rows)
        means, pairs = aggregate(rows, scenes, arms, "rate", FIELDS)
        export(phase + "_means", means, write)
        export(phase + "_paired", pairs, write)
        checks = evaluate(rows)
        export(phase + "_checks", checks, write)
        print(phase, len(rows), checks)


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        report("--write" in sys.argv)
