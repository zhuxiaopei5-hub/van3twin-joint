"""Parity per 600 source frames; two more tail frames are billed separately."""

ADVANCE = 1 << 24
ADAPT = 1 << 25


def parity(mode, seq):
    if not int(mode) & ADAPT:
        return 8
    tier = (int(seq) >> 13) & 3
    assert tier < 3
    return (8, 32, 64)[tier]
