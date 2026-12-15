from pathlib import Path

from loss_config import ARMS as OLD
from settings import ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = {k: OLD[k] for k in ("control", "rssi", "dist", "rate", "loss")}
method, base = OLD["loss"]
assert base & 32 and not base & (8 | 262144)
ARMS["rolling"] = (method, base | 8)
RADIO = {a: ARMS[a] for a in ("control", "loss", "rolling")}
RADIO.update(stall=(method, base | 262144), adaptive=(method, base | 8 | 262144))
STAGES = {
    "focus": (
        ["R1", "R2", "R3", "R4", "R6"],
        range(611, 613),
        ["control", "loss", "rolling"],
    ),
    "routes": (ROUTES, range(621, 626), list(ARMS)),
}

RADIO["recover"] = method, base | 8 | 16 | 262144
