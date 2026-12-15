"""Interventions on offered load or budget, one factor at a time."""

import os
from concurrent.futures import ThreadPoolExecutor

from run_oracle import baseline, one, save


def jobs():
    for r in baseline():
        yield dict(r, limit_bytes=str(int(r["limit_bytes"]) * 5 // 4)), "bytes"
        if r["period_ms"] == "150":
            for p in (160, 180):
                duration = round(1000 * float(r["deadline_s"])) - 3160
                yield (
                    dict(
                        r,
                        period_ms=str(p),
                        original="150",
                        eligible=str(1 + (duration - 1000) // p),
                        generated=str(600 * ((duration + p - 1) // p)),
                    ),
                    f"load{p}",
                )


if __name__ == "__main__":
    with ThreadPoolExecutor(int(os.getenv("JOBS", "6"))) as pool:
        save("resource", list(pool.map(one, jobs())))
