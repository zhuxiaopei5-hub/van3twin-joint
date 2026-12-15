"""Verify paired inputs, resource limits, delivery outcomes and admission timing."""

import csv
import sys

from loss_config import ARMS, OUT, STAGES
from verify_coverage import validate_runs
from verify_due import FIELDS, INVARIANTS, key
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
    reference = {key(r): r for r in rows if r["arm"] == "rate"}
    for x in rows:
        assert int(x["max_behind_ms"]) <= 3000
        if x["arm"] == "loss":
            for field in INVARIANTS + ["sites", "decisions", "grants"]:
                assert x[field] == reference[key(x)][field], (key(x), field)
    return rows


def inspect_phase(phase, write=False):
    rows = matched(phase)
    validate_audit(phase, rows, read, "loss", "rate")
    ref = {(key(r), r["arm"]): r for r in rows if r["arm"] in ("rate", "conf")}
    todo = {(idx, q) for idx in ref for q in range(3)}
    for a in read(phase + "_forecast"):
        idx = key(a), a["arm"]
        todo.remove((idx, int(a["quality"])))
        assert a["binary"] == ref[idx]["binary"]
        assert (
            0
            <= int(a["weak"])
            <= int(a["observed"])
            <= int(a["reports"])
            <= int(ref[idx]["decisions"])
        )
    assert not todo
    checks = evaluate(rows, "loss", "rate")
    print(phase, len(rows), checks, flush=True)
    scenes, _, arms = STAGES[phase]
    means, pairs = aggregate(rows, scenes, arms, "loss", FIELDS)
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
