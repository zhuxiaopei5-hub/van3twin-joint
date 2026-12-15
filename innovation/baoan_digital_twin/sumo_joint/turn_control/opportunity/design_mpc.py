"""Flags affect only local decisions, never packet format or radio configuration."""

from pathlib import Path

from settings import ROUTES
from study_yield import ARMS as PREVIOUS

OUT = Path(__file__).resolve().parent / "results"
FLAGS = {"slots": 4, "batch": 2, "fixed_site": 6, "fixed_rate": 15, "planner": 7}
ARMS = {a: PREVIOUS[a] for a in ("control", "capacity", "horizon", "joint_yield")}
ARMS.update({a: PREVIOUS["horizon" if a == "slots" else "joint_yield"] for a in FLAGS})
PILOT = list(ARMS)
ARMS.update({a: PREVIOUS[a] for a in ("rssi", "dist")})
STAGES = {
    "target": (["R3"], range(721, 723), PILOT),
    "focus": (["R1", "R2", "R3", "R4", "R6"], range(721, 723), PILOT),
    "routes": (ROUTES, range(731, 736), list(ARMS)),
}
