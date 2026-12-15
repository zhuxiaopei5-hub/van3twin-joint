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


def validate_pairs(phase, stages, methods, reader, baseline, candidate):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    scenes, seeds, arms = stages[phase]
    rows = validate_runs(reader(phase), scenes, seeds, arms, methods)
    reference = {key(r): r for r in rows if r["arm"] == baseline}
    for x in rows:
        assert int(x["max_behind_ms"]) <= 3000
        if x["arm"] == candidate:
            for field in INVARIANTS + ["sites", "decisions", "grants"]:
                assert x[field] == reference[key(x)][field], (key(x), field)
    return rows


def verify_tables(
    phase, write, rows, stages, reader, save, baseline, candidate, forecasts
):
    validate_audit(phase, rows, reader, candidate, baseline)
    ref = {(key(r), r["arm"]): r for r in rows if r["arm"] in forecasts}
    todo = {(idx, q) for idx in ref for q in range(3)}
    for a in reader(phase + "_forecast"):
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
    checks = evaluate(rows, candidate, baseline)
    print(phase, len(rows), checks, flush=True)
    scenes, _, arms = stages[phase]
    means, pairs = aggregate(rows, scenes, arms, candidate, FIELDS)
    for name, data in [("checks", checks), ("means", means), ("paired", pairs)]:
        save(phase + "_" + name, data, write)
    return rows[0]["binary"], all(x["passed"] for x in checks)


def matched(phase):
    return validate_pairs(phase, STAGES, ARMS, read, "rate", "loss")


def inspect_phase(phase, write=False):
    return verify_tables(
        phase,
        write,
        matched(phase),
        STAGES,
        read,
        export,
        "rate",
        "loss",
        ("rate", "conf"),
    )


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
