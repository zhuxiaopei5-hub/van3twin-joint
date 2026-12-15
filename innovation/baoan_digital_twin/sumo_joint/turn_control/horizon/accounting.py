"""Count only released frames. Outstanding authorizations still consume budget."""

from coverage_guard.coding import parity


def no_end(row):
    if int(row.get("revision", 0)) == 6:
        return (int(row["mode"]) & (65536 | 16)) == (65536 | 16)
    return row["arm"] in ("blind", "horizon") or (
        int(row.get("revision", 0)) in (3, 4, 5)
        and row["arm"] in ("repair", "queue", "joint_yield")
    )


def reconcile(row, totals, extra, issued, limits, end):
    source = int(row["issued"]) - totals[0]
    overhead = extra - totals[2]
    assert min(source, overhead) >= 0
    if source + overhead:
        last = max(issued.values())
        grant = next(x for x in reversed(list(limits.values())) if int(x["limit"]))
        blocks = int(grant["limit"])
        assert sum(t == last for t in issued.values()) == blocks
        assert (
            end - last
            <= 0.012
            + (
                int(grant["prefix"])
                + blocks * (602 + parity(row["mode"], grant["seq"]))
            )
            * 0.000243734286969
            + 0.002
        )
        assert source <= 600 * blocks and overhead <= blocks * (
            2 + parity(row["mode"], grant["seq"])
        )
        assert (
            int(row["decoded"])
            <= int(row["issued"]) - source + int(row["repair_tx"]) + totals[2]
        )
    row.update(cut_source=source, cut_extra=overhead)


def validate(row):
    assert int(row["mode"]) & 65536 and int(row["mode"]) & 16
    cut = int(row["cut_source"])
    extra = int(row["cut_extra"])
    assert 0 <= cut <= 7 * 600 and 0 <= extra <= 7 * 66
    assert int(row["sent_bytes"]) == 2208 * (
        int(row["non_payload"]) + int(row["issued"]) - cut
    )
    assert int(row["sent_bytes"]) + 2208 * (
        cut + extra + int(row["repair_frames"]) - int(row["repair_tx"])
    ) <= int(row["limit_bytes"])
    return cut + extra
