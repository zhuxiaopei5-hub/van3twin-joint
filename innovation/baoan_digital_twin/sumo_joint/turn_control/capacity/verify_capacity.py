"""Verify paired inputs, resource limits, delivery outcomes and admission timing."""

import csv
import sys

from capacity_config import ARMS, OUT, STAGES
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
    return validate_pairs(phase, STAGES, ARMS, read, "loss", "capacity")


def inspect_phase(phase, write=False):
    return verify_tables(
        phase,
        write,
        matched(phase),
        STAGES,
        read,
        export,
        "loss",
        "capacity",
        ("loss", "capacity"),
    )


def gate(write=False):
    fingerprint, passed = inspect_phase("focus", write)
    if not passed:
        raise ValueError("Focus validation failed. Stop before six-route evaluation.")
    return fingerprint


if __name__ == "__main__":
    write = "--write" in sys.argv
    fingerprint, stress_ok = inspect_phase("stress", write)
    print("Supplementary stress criteria met:", stress_ok)
    assert fingerprint == gate(write)
    if "--gate" not in sys.argv:
        actual, passed = inspect_phase("routes", write)
        assert fingerprint == actual
        print(
            "Six-route aggregate criteria met"
            if passed
            else "Some objectives missed. See routes_checks.csv"
        )
