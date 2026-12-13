# WiFi / PC5 车辆通信业务过程动图

这份动图按已有的直路仿真日志回放 PC5 信标、车端就绪反馈、RSU 有线授权、WiFi 文件传输、缺帧补传和发送节点切换。画面为 1920 × 1080，循环播放 37.44 秒。

[播放或下载 GIF](./outputs/车辆通信业务过程_实验回放版_20261210.gif)

![车辆通信业务过程关键帧](./outputs/车辆通信业务过程_关键帧_20261210.png)

## 直接重新生成

从仓库根目录进入动图目录，再执行以下命令。动画生成只需读取随目录提供的 CSV 和 JSON，使用 Python 3.10 及以上版本和 Pillow。

```bash
cd animations/vehicle-business-flow
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python render.py --preview
.venv/bin/python render.py
```

脚本使用系统中的简体中文 Noto Sans CJK 字体，字库集合索引为 2。Ubuntu / Debian 可先安装字体。

```bash
sudo apt-get install fonts-noto-cjk
```

脚本查找以下两个文件。其他系统可以修改 `render.py` 中的 `font()`，指向本机同款字体。

```text
/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc
```

`--preview` 生成六个关键场景和一张检查拼图，写入 `work/previews/`。完整运行会重新生成 `outputs/` 下的 GIF 和关键帧，并在 `work/` 记录时间安排、输入哈希和输出统计。全部路径以脚本所在目录为基准。

## 代码与数据的作用

| 文件或目录 | 作用 |
|---|---|
| [render.py](./render.py) | 读取逐帧日志，重建收包、FEC 恢复、授权和切换事件，绘制并编码动图 |
| [data/mobility.csv](./data/mobility.csv) | SUMO 轨迹记录，用于车辆横向位置的时间戳回放 |
| [data/repair-check/](./data/repair-check/) | 缺帧补传功能诊断的逐帧日志、运行参数和结果摘要 |
| [data/mobile-run-1/](./data/mobile-run-1/) | 长文件移动传输第 1 轮的逐帧日志、运行参数和结果摘要 |
| [data/provenance.json](./data/provenance.json) | 输入 SHA-256、片段条件和核对数值 |
| [requirements.txt](./requirements.txt) | 动图生成依赖版本 |
| [outputs/](./outputs/) | 已生成的 GIF 与静态关键帧 |

## 两个回放片段

**第一段展示反馈与补传闭环。** 使用 5.3125 MiB 文件，关闭 FEC，并主动丢弃源帧 7。车辆用 PC5 报告接收位图，RSU 经有线 UDP 通知 WiFi 节点补传。车辆在 4.408022912 秒完成全部 2,560 个源帧的交付。关键控制事件在动画中慢放。

**第二段展示移动中的连续交付。** 使用 136 MiB 文件和开启 FEC 的动态选点第 1 轮。车辆以 5 m/s 沿直路移动，五个 WiFi 节点间距 15 米。日志记录了 22 次发送节点切换，25 个源帧由模型的 FEC 恢复。业务在 22.5 秒停止，最后一个在途源帧于 22.500027687 秒到达，最终收齐或恢复 58,130 / 65,536 个唯一源帧，比例为 88.6993408203125%。本段完整文件的交付状态为未完成。

动画的源帧进度按直接接收或 FEC 恢复的唯一序号计数。速率图按过去 0.5 秒增加的有效源帧字节数计算，包含模型恢复的源帧。道路、设备尺寸和飞行光点用于展示业务路径，车辆横向位置取自轨迹，光点表示当前业务动作。无线信道的 0.1 秒采样变化已经影响到保存的收包事件。

这两份日志产生于 2026 年 11 月的原直路实验，动图制作于 2026 年 12 月 10 日。仓库根目录的 README、`crossroad-reception.cc` 和运行脚本描述当前联合仿真主工程。该子目录用于保留这一版动图的生成代码及对应输入。
