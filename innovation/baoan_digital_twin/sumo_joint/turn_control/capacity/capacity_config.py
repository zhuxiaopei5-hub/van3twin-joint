from pathlib import Path

from loss_config import ARMS as OLD
from settings import ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = {k: OLD[k] for k in ("control", "rssi", "dist", "loss")}
method, base = OLD["loss"]
assert base & 32 and not base & (8 | 16 | 262144)
ARMS["capacity"] = (method, base | 16)
STAGES = {
    "focus": (
        ["R1", "R2", "R3", "R4", "R6"],
        range(651, 653),
        ["control", "loss", "capacity"],
    ),
    "stress": (
        ["R3", "R4", "R5_dual"],
        range(651, 654),
        ["control", "loss", "capacity"],
    ),
    "routes": (ROUTES, range(661, 666), list(ARMS)),
}
