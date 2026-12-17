from pathlib import Path

from settings import ARMS, BASE, ROUTES

OUT = Path(__file__).resolve().parent / "results"
REF = ARMS["recover"][1]
MODES = {a: ARMS[a] for a in ["control", "rssi", "dist", "recover"]}
MODES.update(
    escape=(BASE, REF | 2097152),
    service=(BASE, REF | 4194304),
    urgent=(BASE, REF | 2097152 | 4194304),
    extended=(BASE, REF | 2097152 | 4194304 | 8388608),
)
FOCUS = ["R2"]
STAGES = {
    "pilot": (FOCUS, [441], list(MODES)),
    "validation": (FOCUS, range(442, 447), list(MODES)),
    "routes": (
        ROUTES,
        range(451, 456),
        ["control", "rssi", "dist", "recover", "urgent", "extended"],
    ),
}
