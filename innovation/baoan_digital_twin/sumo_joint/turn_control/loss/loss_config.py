from pathlib import Path

from conf_config import ARMS as PREVIOUS
from settings import ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = {k: PREVIOUS[k] for k in ("control", "rssi", "dist", "rate", "conf")}
method, flags = ARMS["rate"]
assert not flags & 2 and flags & 32
ARMS["loss"] = method, flags | 2
STAGES = {
    "focus": (
        ["R1", "R2", "R3", "R4", "R6"],
        range(581, 583),
        ["control", "rate", "conf", "loss"],
    ),
    "routes": (ROUTES, range(591, 596), list(ARMS)),
}
