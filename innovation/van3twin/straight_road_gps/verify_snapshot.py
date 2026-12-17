"""Validate the archived simulation and compare its station medians with road samples."""
import csv
import gzip
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
archive = root / "run1"


def read_csv(path):
    with path.open(newline="") as stream:
        yield from csv.DictReader(stream)


def verify():
    if not __debug__:
        raise SystemExit("Do not disable assertions.")
    saved = json.loads((archive / "validation.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        shutil.copyfile(archive / "run.json", scratch / "run.json")
        for name in saved["logs"]:
            src = archive / name
            if src.exists():
                shutil.copyfile(src, scratch / name)
            else:
                with gzip.open(str(src) + ".gz") as inp, (scratch / name).open("wb") as out:
                    shutil.copyfileobj(inp, out)
        subprocess.run([sys.executable, "-E", str(root / "tools/validate.py"), tmp],
                       check=True, stdout=subprocess.DEVNULL)
        assert json.loads((scratch / "validation.json").read_text()) == saved

    sources = [("02_ns3", archive / "vehicle_rx.csv", "signal_dbm"),
               ("03_road", root / "reference/wifi_real.csv", "rssi1_dbm")]
    summary = list(read_csv(root / "graphics/summary.csv"))
    assert len(summary) == 10
    for source, path, key in sources:
        stations = {n: [] for n in range(1, 6)}
        for row in read_csv(path):
            stations[int(row["wifi"])].append(float(row[key]))
        for n, values in stations.items():
            matches = [r for r in summary if r["source"] == source and int(r["wifi"]) == n]
            assert len(matches) == 1 and len(values) == int(matches[0]["rx_frames"])
            assert abs(statistics.median(values) - float(matches[0]["all_frames_median_dbm"])) <= 0.000051
        print(source, sum(map(len, stations.values())), "received frames, all 5 medians verified")


if __name__ == "__main__":
    verify()
