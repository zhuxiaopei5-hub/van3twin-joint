from pathlib import Path

OUT = Path(__file__).resolve().parent / "results"
BASE = "COST226495"
ADAPT = 7908 | 8192 | 16384 | 32768 | 65536 | 131072
ARMS = {
    "control": (BASE, 262144),
    "rssi": ("RSSI", 0),
    "dist": ("DIST", 0),
    "adaptive": (BASE, ADAPT),
    "recover": (BASE, ADAPT | 524288 | 1048576),
}
OLD = {"control": (BASE, 0), "adaptive": ARMS["adaptive"], "recover": ARMS["recover"]}
ROUTES = ["R1", "R2", "R3", "R4", "R5_dual", "R6"]
EXTRA = {"early": (BASE, ADAPT | 524288), "restore": (BASE, ADAPT | 1048576)}
