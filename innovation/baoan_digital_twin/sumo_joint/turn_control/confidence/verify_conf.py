"""Verify paired inputs, resource limits, delivery outcomes and admission timing."""

import csv
import sys

from conf_config import ARMS, OUT, STAGES
from verify_coverage import validate_runs
from verify_due import FIELDS
from verify_net import aggregate
from verify_rate import evaluate, validate_audit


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


def inspect_phase(phase, write=False):
    rows = matched(phase)
    validate_audit(phase, rows, read, "conf", "rate")
    checks = evaluate(rows, "conf", "rate")
    print(phase, len(rows), checks, flush=True)
    scenes, _, arms = STAGES[phase]
    means, pairs = aggregate(rows, scenes, arms, "conf", FIELDS)
    for name, data in [("checks", checks), ("means", means), ("paired", pairs)]:
        export(phase + "_" + name, data, write)
    return rows[0]["binary"], all(x["passed"] for x in checks)


def gate(write=False):
    fingerprint, passed = inspect_phase("focus", write)
    if not passed:
        raise ValueError("Focus validation failed. Stop before six-route evaluation.")
    return fingerprint


if __name__ == "__main__":
    write = "--write" in sys.argv
    fingerprint = gate(write)
    if "--gate" not in sys.argv:
        actual, passed = inspect_phase("routes", write)
        assert fingerprint == actual
        print(
            "All objectives met"
            if passed
            else "Some objectives missed. See routes_checks.csv"
        )
