from pathlib import Path

from due_config import ARMS as PREVIOUS
from settings import BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
AGE = 1 << 28
WIDE = 1 << 29
ESTIMATE = 1 << 30
ARMS = {a: PREVIOUS[a] for a in ["control", "rssi", "dist", "due"]}
REF = ARMS["due"][1]
ARMS.update(
    guard=(BASE, REF | AGE),
    wide_age=(BASE, REF | AGE | WIDE),
    age=(BASE, REF | AGE | WIDE | ESTIMATE),
)
STAGES = {
    "focus": (
        ["R3", "R5_dual"],
        range(521, 526),
        ["control", "due", "guard", "wide_age", "age"],
    ),
    "routes": (ROUTES, range(531, 536), ["control", "rssi", "dist", "due", "age"]),
}
