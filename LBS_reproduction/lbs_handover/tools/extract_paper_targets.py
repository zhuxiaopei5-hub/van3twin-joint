#!/usr/bin/env python3
"""Recover table values and approximate vector-figure targets from public v1.

Read-only processing of the downloaded TeX/PDF files; no TeX is executed.
Usage: python3 tools/extract_paper_targets.py --source-dir DIR --output-dir DIR
"""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

KS = [0, 2, 4, 8, 16, 32]
ALGORITHMS = ["A3_1dB", "A3_3dB", "DIST", "PROB"]
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def polygons(path):
    result = []
    for part in path.split("Z")[:6]:
        numbers = [float(x) for x in re.findall(NUMBER, part)]
        if len(numbers) != 8:
            return []
        result.append(list(zip(numbers[0::2], numbers[1::2])))
    return result if len(result) == 6 else []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.source_dir, args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    rows, sources = [], []

    def add(metric, algorithm, values, file, method):
        assert len(values) == 6
        for k, value in zip(KS, values):
            rows.append(dict(metric=metric, algorithm=algorithm, K=k,
                             value=value, sourceFile=file, method=method))

    tex = (source / "bare_adv.tex").read_text()
    labels = ["Comm-RSRPoffset=1dB", "Comm-RSRPoffset=3dB",
              "ISAC Distance-based", "ISAC Probability-based"]
    for label, algorithm in zip(labels, ALGORITHMS):
        line = next(line for line in tex.splitlines() if line.startswith(" " + label))
        values = [float(x) for x in re.findall(r"\\num\{([^}]+)\}", line)]
        add("BER", algorithm, values, "bare_adv.tex/Table III", "exact_table")

    files = ["HO_rate1", "Interruption_percentage_cropped", "Throughput",
             "Outage_probability1_cropped"]
    with tempfile.TemporaryDirectory(prefix="lbs-paper-targets-") as tmp:
        for name in files:
            pdf = source / (name + ".pdf")
            svg = Path(tmp) / (name + ".svg")
            subprocess.run(["pdftocairo", "-svg", str(pdf), str(svg)], check=True)
            root = ET.parse(svg).getroot()
            paths = [e.attrib for e in root.iter() if e.tag.endswith("}path")]
            sources.append(dict(file=pdf.name, sha256=hashlib.sha256(pdf.read_bytes()).hexdigest()))
            if name == "Throughput":
                lines = [a for a in paths if a.get("stroke") and
                         a.get("d", "").count("L") == 5 and a["d"].startswith("M 73 ")]
                assert len(lines) == 4
                for algorithm, line in zip(ALGORITHMS, lines):
                    numbers = [float(x) for x in re.findall(NUMBER, line["d"])]
                    values = [250 + (433 + y) * 3.5 / 397 for y in numbers[1::2]]
                    add("throughputMbps", algorithm, values, pdf.name, "approximate_vector_figure")
                continue
            bars = [(a, polygons(a.get("d", ""))) for a in paths if a.get("fill")]
            bars = [(a, p) for a, p in bars if p and a["fill"] != "rgb(100%, 100%, 100%)"]
            if name != "Outage_probability1_cropped":
                assert len(bars) == 4
                if name == "HO_rate1":
                    metric, bottom, scale = "handoverRate", 374, .4 / 343
                else:
                    metric, bottom, scale = "interruptionPercent", 423.8125, 1.8 / (423.8125 - 16.433594)
                for algorithm, (_, p) in zip(ALGORITHMS, bars):
                    values = [(bottom - min(y for _, y in polygon)) * scale for polygon in p]
                    add(metric, algorithm, values, pdf.name, "approximate_vector_figure")
            else:
                colors = list(dict.fromkeys(a["fill"] for a, _ in bars))
                assert len(colors) == 4
                recovered = {}
                for a, p in bars:
                    middle = sum(x for polygon in p for x, _ in polygon) / 24
                    panel = 0 if middle < 300 else 1 if middle < 610 else 2
                    values = [(386.394531 - min(y for _, y in polygon)) * 15 /
                              (386.394531 - 32.085938) for polygon in p]
                    recovered[panel, colors.index(a["fill"])] = values
                for panel, metric in enumerate(["outageLoSPercent", "outageBER1e2Percent", "outageBER1e3Percent"]):
                    for a, algorithm in enumerate(ALGORITHMS):
                        values = recovered.get((panel, a), [0.] * 6)
                        assert (panel, a) in recovered or (panel == 0 and a >= 2)
                        add(metric, algorithm, values, pdf.name, "approximate_vector_figure")
    sources.append(dict(file="bare_adv.tex", sha256=hashlib.sha256((source / "bare_adv.tex").read_bytes()).hexdigest()))
    with (output / "paper_targets.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    provenance = dict(paper="Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks",
                      version="arXiv:2511.05195v1", url="https://arxiv.org/abs/2511.05195",
                      sourceUrl="https://arxiv.org/src/2511.05195v1", sources=sources,
                      method="Table III: TeX numeric literals. Figs 6-9: PDF vector coordinates and axis limits.",
                      limits="Figure values are digitized approximations, not author raw data. Zero LoS bars visually checked.")
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n")
    print(f"Recovered {len(rows)} targets: 24 exact table entries and {len(rows)-24} approximate figure points")


if __name__ == "__main__":
    main()
