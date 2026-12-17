"""Matched per-route comparisons, same axes for the two loads in each panel."""

import os

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from verify_net import OUT, ROADS, read


def draw(out, rows, baseline, title, base_label):
    font = os.getenv(
        "BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    )
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(
            fname=font
        ).get_name()
    mpl.rcParams.update({"svg.hashsalt": "net-baoan", "axes.unicode_minus": False})
    pairs = {
        (r["scene"], int(r["period_ms"]), r["metric"]): float(r["delta"])
        for r in rows
        if r["baseline"] == baseline
    }
    fig = plt.figure(figsize=(12, 6.6))
    navy = "#17344b"
    gray = "#50697f"
    colors = ["#006e66", "#995221"]
    fig.text(
        0.05,
        0.904,
        title,
        weight="bold",
        fontsize=20,
        color=navy,
    )
    fig.text(
        0.05,
        0.839,
        f"每条路线各 5 对运行，同一观测和探测时序。各列均以向右为改善，零线表示与{base_label}持平。",
        color=gray,
        fontsize=11,
    )
    for k, (p, txt) in enumerate([(150, "69.632 Mbps"), (200, "52.224 Mbps")]):
        fig.text(0.72 + 0.122 * k, 0.919, "●  " + txt, fontsize=11, color=colors[k])
    for j, (metric, label, factor) in enumerate(
        [
            ("goodput_mbps", "有效吞吐增量（Mbps）", 1),
            ("switches", "切换减少量（次）", -1),
            ("repair_tx", "补发减少量（帧）", -1),
        ]
    ):
        ax = fig.add_axes([0.09 + 0.31 * j, 0.18, 0.264, 0.563])
        ax.set_title(label, color=navy, size=13, pad=12)
        keys = ROADS + ["all"]
        values = [factor * pairs[s, p, metric] for s in keys for p in (150, 200)]
        span = max(0.01, max(map(abs, values)))
        ax.set_xlim(
            min(0, min(values)) - 0.28 * span, max(0, max(values)) + 0.28 * span
        )
        ax.set_ylim(len(keys) - 0.4, -0.55)
        ax.axvline(0, color="#9babb9", lw=1)
        ax.axhline(len(keys) - 1.5, color="#bac6d1", lw=0.9, ls="--")
        for i, s in enumerate(keys):
            for k, p in enumerate([150, 200]):
                z = factor * pairs[s, p, metric]
                y = i + 0.18 * (2 * k - 1)
                ax.plot([0, z], [y, y], lw=2.2, color=colors[k], alpha=0.55)
                ax.scatter(z, y, s=19, c=colors[k], zorder=3)
                sign = 1 if z >= 0 else -1
                text = (
                    "0"
                    if abs(z) < 1e-6
                    else (
                        f"{z:+.2f}"
                        if j == 0 or (j == 1 and s == "all" and baseline == "net")
                        else f"{z:+.1f}"
                        if j == 1
                        else f"{z:+,.0f}"
                    )
                )
                ax.text(
                    z + 0.04 * sign * span,
                    y,
                    text,
                    color=colors[k],
                    ha="right" if sign < 0 else "left",
                    va="center",
                    size=9,
                )
        ax.set_yticks(
            range(len(keys)), ROADS + ["均值"] if j == 0 else [""] * len(keys)
        )
        ax.tick_params(colors=gray, length=0, pad=6)
        ax.spines[:].set_visible(False)
        ax.grid(axis="x", color="#e6ecf1", lw=0.6)
        ax.set_axisbelow(True)
    fig.text(
        0.05,
        0.045,
        "SUMO 自车轨迹，合成侧方货车，双频 Sionna RT 信道。均值按路线等权计算。",
        color=gray,
        fontsize=10,
    )
    fig.savefig(out / "comparison.svg", metadata={"Date": None})
    fig.savefig(out / "comparison.png", dpi=130)
    plt.close(fig)
    svg = out / "comparison.svg"
    svg.write_text(
        "".join(line.rstrip() + "\n" for line in svg.read_text().splitlines())
    )


def main():
    draw(OUT, read("paired"), "rssi", "宝安六路线  /  净收益策略与 RSSI 对比", " RSSI ")


if __name__ == "__main__":
    main()
