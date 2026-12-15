from pathlib import Path

from capacity_config import ARMS as OLD
from settings import ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = OLD.copy()
method, flags = ARMS["capacity"]
assert not flags & (8 | 65536)
ARMS["matched"] = method, flags | 8
ARMS["blind"] = method, flags | 65536
ARMS["horizon"] = method, flags | 65536 | 8
PILOT = ["control", "loss", "capacity", "matched", "blind", "horizon"]
STAGES = {
    "target": (["R4", "R6"], range(681, 683), PILOT),
    "focus": (["R1", "R2", "R3", "R4", "R6"], range(681, 683), PILOT),
    "routes": (ROUTES, range(691, 696), list(ARMS)),
}
STAGES["cross"] = (["R4", "R6"], range(683, 685), PILOT)
for name in ("target", "focus"):
    STAGES[name + "2"] = (STAGES[name][0], range(683, 685), PILOT)
