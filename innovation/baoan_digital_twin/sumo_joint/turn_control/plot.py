"""Vector comparison of a fixed business window against the time spent turning."""

import os

import matplotlib as mpl
import matplotlib.pyplot as plt
from analyze import OUT, read


def main():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.exists(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams["svg.hashsalt"] = "baoan"
    mpl.rcParams["axes.unicode_minus"] = False
    mpl.rcParams["text.color"] = "#122f45"
    keys = ["R1_turn1", "R3_turn1", "R4_turn1", "R4_turn2", "R5_turn1", "R6_turn1", "R6_turn2"]
    labels = [
        "R1  右转",
        "R3  左转",
        "R4  第一次右转",
        "R4  第二次左转",
        "R5  右转",
        "R6  第一次右转",
        "R6  第二次右转",
    ]
    s = {(r["group"], r["method"]): r for r in read("summary")}
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.7))
    fig.subplots_adjust(left=0.16, right=0.94, top=0.73, bottom=0.17, wspace=0.22)
    fig.text(0.04, 0.9, "深圳宝安  /  七次转弯中，按需策略相对 RSSI 的变化", weight="bold", size=18)
    fig.text(
        0.04,
        0.83,
        "同轨迹配对  ·  ns-3 运行号 161–165  ·  每个窗口 5 次均值  ·  正值表示按需策略更高",
        color="#53677a",
        size=11,
    )
    for j, (key, title) in enumerate(
        [
            ("decoded_pct", "19.34 秒业务窗口解码率差值（百分点）"),
            ("turn_decoded", "实际弯中解码源帧数差值（帧）"),
        ]
    ):
        ax = axes[j]
        v = [float(s[l, "GUARD"][key]) - float(s[l, "RSSI"][key]) for l in keys]
        bound = max(max(abs(x) for x in v), 1)
        ax.set_xlim(-0.65 * bound, 1.45 * bound)
        ax.set_ylim(6.55, -0.55)
        ax.set_title(title, fontsize=12, loc="left", pad=8, color="#122f45")
        ax.spines[:].set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])
        for i, x in enumerate(v):
            if i % 2 == 0:
                ax.axhspan(i - 0.48, i + 0.48, color="#f1f5f7", zorder=0)
            if j == 0:
                ax.text(-0.72 * bound, i, labels[i], ha="right", va="center", fontsize=11)
            color = "#06786f" if x >= 0 else "#bd4e31"
            ax.barh(i, x, color=color, height=0.40)
            text = (f"{x:+.2f}" if j == 0 else f"{x:+.0f}") if x else "0"
            ax.text(
                x + (0.04 if x >= 0 else -0.04) * bound,
                i,
                text,
                va="center",
                ha="left" if x >= 0 else "right",
                color=color,
                fontsize=11,
            )
        ax.axvline(0, color="#657c8b", linewidth=1)
    fig.text(
        0.04,
        0.064,
        "弯中按航向变化划定，计入该时段内解码完成的源帧。R4 末段为模拟支路，部分路线共享相同路段。",
        size=10,
        color="#526579",
    )
    fig.savefig(OUT / "turns.svg", metadata={"Date": None})
    svg = OUT / "turns.svg"
    svg.write_text("".join(line.rstrip() + "\n" for line in svg.read_text().splitlines()))
    fig.savefig(OUT / "turns.png", dpi=135)


if __name__ == "__main__":
    main()
