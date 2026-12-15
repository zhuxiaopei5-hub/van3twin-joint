"""Account for deadlines at fixed distances from each session's actual end."""

from collections import defaultdict

from verify_due import key

BANDS = ("0-2", "2-5", "5-10", "10+")


def events(row, old, new, decoded):
    n = int(row["eligible"])
    stop = round(1000 * float(row["deadline_s"]))
    p = int(row["period_ms"])
    clocks = [{order[j]: t for j, t in decoded.items()} for order in (old, new)]
    for i in range(n):
        due = 4160 + i * p
        left = stop - due
        assert left >= 0
        label = BANDS[sum(left >= b for b in [2000, 5000, 10000])]
        a, b = (i in clock and clock[i] <= due for clock in clocks)
        yield key(row), label, a, b


def summarize(events, live):
    bins = defaultdict(list)
    for k, label, a, b in events:
        for scene in ("all", k[0]):
            bins[k[1], scene, label].append((a, b))
    for p, scene in sorted({(p, s) for p, s, _ in bins}):
        delta = 0
        for band in BANDS:
            records = bins[p, scene, band]
            old = sum(a for a, _ in records)
            new = sum(b for _, b in records)
            delta += new - old
            yield {
                "period_ms": p,
                "case": scene,
                "remaining_s": band,
                "eligible": len(records),
                "loss": old,
                "capacity": new,
                "gained": sum(b and not a for a, b in records),
                "displaced": sum(a and not b for a, b in records),
                "net": new - old,
            }
        assert delta == sum(
            int(x["ontime"]) - int(live[k, "loss"]["ontime"])
            for (k, arm), x in live.items()
            if arm == "capacity" and k[1] == p and scene in ("all", k[0])
        )
