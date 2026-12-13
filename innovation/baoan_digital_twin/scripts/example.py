"""Plot the Route 6 street corner with measured RT ray vertices and gain histories."""

import csv
import json
import os
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
from trace import ROOT

from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.collections import PolyCollection

font = Path(os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"))
if font.is_file():
    font_manager.fontManager.addfont(str(font))
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(font)).get_name()
plt.rcParams.update({"axes.unicode_minus": False, "svg.fonttype": "path", "font.size": 11})
all_rows = list(csv.DictReader((ROOT / "results/channels.csv").open()))
rows = [
    r
    for r in all_rows
    if r["route"] == "6" and r["frequency_hz"] == "35000000000" and float(r["time_s"]) >= 32
]
lbs = json.loads((ROOT / "inputs/lbs.json").read_text())
data = json.loads((ROOT / "inputs/geometry.json").read_text())
rays = json.loads((ROOT / "results/rays_r6.json").read_text())
navy = "#112c43"
turq = "#008574"
rust = "#c74722"
sky = "#317ac5"
fig = plt.figure(figsize=(14.5, 6.75), facecolor="#f7f9fb")
fig.text(0.043, 0.94, "宝安街谷中的直达路径与反射路径", size=22, color=navy, weight="bold")
fig.text(
    0.044,
    0.885,
    "路线 6    /    35 GHz    /    车辆接收高度 1.5 m    /    采样间隔 100 ms",
    size=12,
    color="#415871",
)
ax = fig.add_axes([0.04, 0.16, 0.45, 0.645])
ax.set_aspect("equal")
ax.set(xlim=(144, 380), ylim=(28, 196))
ax.axis("off")
ax.add_collection(PolyCollection([[(144, 28), (380, 28), (380, 196), (144, 196)]], fc="#e5ecec"))
for key, z, ts in data["layers"]:
    if key == "Asphalt":
        ax.add_collection(PolyCollection(ts, fc="#ffffff", edgecolors="#ffffff", lw=0.35))
for b in data["buildings"]:
    color = "#9eafbe" if b["h"] > 25 else "#c5d0da"
    ax.add_collection(
        PolyCollection(b["tri"], fc=color, ec=color, lw=0.4, zorder=1 + b["h"] * 0.005)
    )
xs, ys = zip(*[s[1:] for s in lbs["routes"][-1]])
ax.plot(xs, ys, c=sky, lw=2.6)
ax.annotate(
    "",
    xy=(xs[-1], ys[-1]),
    xytext=(xs[-10], ys[-10]),
    arrowprops=dict(color=sky, arrowstyle="-|>", mutation_scale=17, lw=2),
)
for ray in rays:
    if ray["site"] == 6 and ray["interactions"] == 0:
        raise ValueError()
for site, color, offset in [(6, rust, (-12, -22)), (9, turq, (-27, -23))]:
    sample = max([p for p in rays if p["site"] == site], key=lambda p: p["power"])
    pts = np.array(sample["points"])
    a, b = pts[0, :2]
    x, y = pts[-1, :2]
    if site == 6:
        ax.plot([a, x], [b, y], ls="--", color="#814437", lw=1.3)
    ax.plot(pts[:, 0], pts[:, 1], c=color, lw=2.6, zorder=4)
    ax.scatter(a, b, c=color, s=92, edgecolor="white", zorder=6)
    ax.annotate(
        f"{site} 号站",
        (a, b),
        xytext=offset,
        textcoords="offset points",
        color=color,
        weight="bold",
        zorder=7,
    )
    if site == 6:
        for px, py, pz in pts[1:-1]:
            ax.scatter(px, py, marker="D", c=rust, s=39, edgecolor="white", zorder=6)
ax.scatter(x, y, c=navy, s=75, edgecolor="white", zorder=8)
ax.annotate("车辆", (x, y), xytext=(9, 9), textcoords="offset points", weight="bold", color=navy)
ax.text(151, 185, "38.0 s 位置俯视图", color=navy, weight="bold", va="center")
ax.plot([153, 173], [38, 38], c=navy, lw=2)
ax.text(163, 42, "20 m", ha="center", fontsize=9, color=navy)
fig.text(
    0.053,
    0.103,
    "蓝线为轨迹，彩色实线为各站最强路径的水平投影，虚线为被遮挡的直线。",
    color="#455e71",
    size=10,
)
g = fig.add_axes([0.557, 0.234, 0.408, 0.535], facecolor="white")
g.axvspan(37.1, 40, fc="#fff0e8")
g.grid(axis="y", lw=0.7, c="#dbe4e9")
for site, color in [(6, rust), (9, turq)]:
    rs = [r for r in rows if int(r["site"]) == site]
    ts = [float(r["time_s"]) for r in rs]
    ys = [float(r["incoherent_gain_db"] or "nan") for r in rs]
    g.plot(ts, ys, color=color, lw=2.5, label=f"{site} 号站")
    g.scatter(38, ys[ts.index(38)], color=color, s=50, ec="white", zorder=5)
g.axvline(37.1, c=rust, lw=1, ls="--")
g.text(37.18, -80, "6 号站失去直达径", color=rust, fontsize=10)
g.set(xlim=(32, 40), ylim=(-142, -76), xlabel="行驶时间（s）", ylabel="非相干路径增益（dB）")
g.set_xticks(range(32, 41))
g.spines[["top", "left", "right"]].set_visible(False)
g.spines["bottom"].set_color("#c4cfd9")
g.tick_params(colors=navy, length=0, pad=7)
g.legend(loc="lower left", frameon=False, ncol=2)
fig.text(0.557, 0.808, "相同接收位置下的两站增益", weight="bold", size=14, color=navy)
fig.text(
    0.557,
    0.103,
    "6 号站在 37.1 s 失去直达路径，断线处未求得路径。9 号站持续直视。",
    color="#455e71",
    size=10,
)
fig.text(
    0.052,
    0.037,
    "© OpenStreetMap contributors   ·   Sionna RT 2.2.1   ·   静态场景仿真，未计入天线波束赋形和协议开销",
    size=9,
    color="#5e7083",
)
for ext in ["png", "svg"]:
    fig.savefig(ROOT / f"previews/route6.{ext}", dpi=145)

# Keep generated SVG paths clean in Git without changing their whitespace boundaries.
svg = ROOT / "previews/route6.svg"
svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
