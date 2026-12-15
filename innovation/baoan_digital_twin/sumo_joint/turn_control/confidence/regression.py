"""Replay the original R4/R6 failure seeds separately from the six-route sample."""

import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from conf_config import ARMS
from verify_conf import export, gate, read
from verify_due import key
from verify_rate import matched as previous


def run():
    from audit_due import count
    from diagnostic import detail
    from experiment_coverage import trial
    from run_study import inputs
    from study_conf import EXE, sha

    if gate() != sha(EXE):
        raise ValueError("Executable does not match the validation runs")
    jobs = [(i, 150, s) for i in inputs(["R4", "R6"]) for s in [551, 553]]
    runs = []
    with ThreadPoolExecutor(5) as pool:
        for batch in (
            [
                (({**c, "label": c["label"] + "_old"}, d, t), p, s, "control")
                for (c, d, t), p, s in jobs
            ],
            [(*j, "control") for j in jobs],
            [(*j, a) for j in jobs for a in ("rate", "conf")],
        ):
            runs.extend(pool.map(partial(trial, binary=EXE, methods=ARMS), batch))
    export("regression", runs, True)
    data = []
    for r in read("regression"):
        if r["arm"] == "control":
            continue
        count(r, "regression")
        data.append(detail(r))
    export("regression_detail", data, True)


def check():
    prior = {key(x): x for x in previous("routes") if x["arm"] == "rate"}
    rows = read("regression")
    assert len(rows) == 16 and {r["binary"] for r in rows} == {
        read("focus")[0]["binary"]
    }
    detail_rows = read("regression_detail")
    assert len(detail_rows) == 8
    for scene in ["R4", "R6"]:
        for seed in ["551", "553"]:
            k = (scene, "150", seed)
            (old,) = [x for x in rows if key(x) == (scene + "_old", "150", seed)]
            assert (
                old["arm"] == "control"
                and old["poll_budget"] == prior[k]["poll_budget"]
            )
            block = [x for x in rows if key(x) == k]
            assert len(block) == 3 and {x["arm"] for x in block} == {
                "control",
                "rate",
                "conf",
            }
            for r in block:
                assert (r["method"], int(r["mode"])) == ARMS[r["arm"]]
                for field in [
                    "observations",
                    "channel",
                    "schedule",
                    "generated",
                    "eligible",
                    "limit_bytes",
                    "motion",
                    "intent",
                    "cue",
                    "mobility",
                    "poll_budget",
                    "probes",
                    "pc5_tx",
                ]:
                    assert prior[k][field] == r[field]
                assert int(r["sent_bytes"]) <= int(r["limit_bytes"])
                if r["arm"] == "rate":
                    for field in (
                        "wire",
                        "sites",
                        "repair_tx",
                        "goodput_mbps",
                        "ontime_pct",
                        "p95_ms",
                        "switches",
                        "max_gap_s",
                    ):
                        assert r[field] == prior[k][field], (k, field)
                if r["arm"] != "control":
                    (a,) = [
                        x for x in detail_rows if key(x) == k and x["arm"] == r["arm"]
                    ]
                    assert r["binary"] == a["binary"] and len(a["via"].split()) == int(
                        a["short_returns"]
                    )
                    print(scene, seed, r["arm"], r["switches"], a["via"])


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    check()
