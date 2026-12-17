from pathlib import Path

from plan import MODES
from settings import BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
# Remove both the fixed and report-controlled advance caps.
ONE = MODES["joint"][1] & ~(65536 | 131072)
FIXED = ONE | (1 << 26)
ARMS = {a: MODES[a] for a in ["control", "rssi", "dist", "joint"]}
ARMS.update(one=(BASE, ONE), fixed=(BASE, FIXED), due=(BASE, FIXED | (1 << 27)))
STAGES = {
    "focus": (
        ["R2", "R4"],
        range(501, 504),
        ["control", "joint", "one", "fixed", "due"],
    ),
    "routes": (ROUTES, range(511, 516), ["control", "rssi", "dist", "joint", "due"]),
}
