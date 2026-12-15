"""Diagnostic upper bounds on the previous grant sequences, never an input to the scheduler."""

from statistics import mean

from ceiling import measure
from verify_coverage import read
from verify_due import export


def main():
    rows = []
    for r in read("routes"):
        if r["arm"] != "joint":
            continue
        row = measure(r)
        row["delivered"] = int(r["ontime"])
        assert row["delivered"] <= row["adaptive"] <= row["three_sec"]
        rows.append(row)
    export("prior_bound", rows, True)
    for p in ("150", "200"):
        print(
            p,
            *[
                round(
                    mean(
                        100 * x[k] / x["eligible"] for x in rows if x["period_ms"] == p
                    ),
                    4,
                )
                for k in ("delivered", "adaptive", "three_sec")
            ],
        )


if __name__ == "__main__":
    main()
