from pathlib import Path

from age_config import ARMS as PREVIOUS
from settings import BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
RATE = 1 << 31
PREDICT = 1 << 17
ARMS = {a: PREVIOUS[a] for a in ["control", "rssi", "dist", "age"]}
REF = ARMS["age"][1]
ARMS.update(instant=(BASE, REF | RATE), rate=(BASE, REF | RATE | PREDICT))
STAGES = {
    "focus": (
        ["R1", "R3", "R5_dual"],
        range(541, 544),
        ["control", "age", "instant", "rate"],
    ),
    "routes": (ROUTES, range(551, 556), ["control", "rssi", "dist", "age", "rate"]),
}
