"""Verify paired inputs, resource limits, delivery outcomes and admission timing."""

import csv
import sys

from horizon_config import ARMS, OUT, STAGES
from verify_loss import validate_pairs, verify_tables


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
    validate_pairs(phase, STAGES, ARMS, read, "capacity", "matched")
    rev = 1 if phase in ("target", "focus", "cross") else 2
    for r in read(phase):
        assert int(r.get("revision", 1)) == rev
        if r["arm"] not in ("blind", "horizon"):
            assert int(r["cut_source"]) == int(r["cut_extra"]) == 0
    return validate_pairs(phase, STAGES, ARMS, read, "blind", "horizon")


def inspect_phase(phase, write=False):
    from statistics import mean

    from verify_rate import evaluate

    rows = matched(phase)
    fingerprint, passed = verify_tables(
        phase,
        write,
        rows,
        STAGES,
        read,
        export,
        "capacity",
        "horizon",
        ("capacity", "horizon"),
    )
    comparisons = []
    for base, method in [
        ("capacity", "matched"),
        ("blind", "horizon"),
        ("capacity", "horizon"),
        ("loss", "horizon"),
    ]:
        for x in evaluate(rows, method, base):
            comparisons.append({"baseline": base, "method": method, **x})
    export(phase + "_comparisons", comparisons, write)

    def m(case, method, field):
        return mean(
            float(r[field])
            for r in rows
            if r["period_ms"] == "150" and r["arm"] == method and r["case"] == case
        )

    objectives = []
    for method in ("matched", "horizon"):
        for case, field, sign in [("R4", "ontime_pct", 1), ("R6", "p95_ms", -1)]:
            old, new = m(case, "capacity", field), m(case, method, field)
            objectives.append(
                {
                    "case": case,
                    "arm": method,
                    "metric": field,
                    "capacity": round(old, 6),
                    "candidate": round(new, 6),
                    "passed": int(sign * (new - old) > 0),
                }
            )
    export(phase + "_objectives", objectives, write)
    return fingerprint, passed and all(
        x["passed"] for x in objectives if x["arm"] == "horizon"
    )


def gate(write=False):
    first, _ = inspect_phase("target2", write)
    digest, passed = inspect_phase("focus2", write)
    if first != digest or not passed:
        raise ValueError("Focus failed. Do not start the six-route study.")
    return digest


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        digest, ok = inspect_phase(phase, "--write" in sys.argv)
        print(phase, "aggregate and R4/R6:", ok)
        if phase == "routes":
            assert digest == gate()
