from pathlib import Path

from rate_config import ARMS as OLD
from settings import BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = {k: OLD[k] for k in ("control", "rssi", "dist", "rate", "age")}
ARMS["conf"] = (BASE, OLD["rate"][1] | 1)
STAGES = {
    "focus": (
        ["R1", "R2", "R3", "R4", "R6"],
        range(561, 563),
        ["control", "rate", "conf"],
    ),
    "routes": (
        ROUTES,
        range(571, 576),
        ["control", "rssi", "dist", "age", "rate", "conf"],
    ),
}
