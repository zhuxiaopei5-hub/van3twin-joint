from pathlib import Path

from coverage_guard.coding import ADAPT, ADVANCE
from design import MODES as PREVIOUS
from settings import BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
REF = PREVIOUS["extended"][1]
MODES = {a: PREVIOUS[a] for a in ["control", "rssi", "dist", "extended"]}
MODES.update(
    advance=(BASE, REF | ADVANCE),
    coded=(BASE, REF | ADAPT),
    joint=(BASE, REF | ADAPT | ADVANCE),
)
FOCUS = ["R3", "R4"]
STAGES = {
    "pilot": (FOCUS, [461], ["control", "extended", "advance", "coded", "joint"]),
    "diagnostic": (["R4"], range(462, 467), ["control", "joint"]),
    "rejected": (FOCUS, range(462, 467), list(MODES)),
    "validation": (FOCUS, range(481, 486), list(MODES)),
    "routes": (
        ROUTES,
        range(491, 496),
        ["control", "rssi", "dist", "extended", "joint"],
    ),
}
