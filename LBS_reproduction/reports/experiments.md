# 2026 年 12 月 16–17 日复现实验

[返回复现首页](../README.md) · [冻结版本说明](RESULTS_SUMMARY.md) · [单独的在线创新实验](../../innovation/link_timing/)

同一条路线上的不同算法共享信道和测量实现。前三轮各有 120 个正式场景，每条路线 20 个种子，共 360 个不同种子。第四轮复用第三轮的场景。跨阶段不能将两个均值直接相减，当成同一批样本上的改进。

| 阶段 | 主要发现 | 结果入口 |
|---|---|---|
| [1　测量与映射](../alignment/) | K=0、A3 1 dB 的中断占比由 17.780% 降至 1.682%，原图约 1.628%。修订后没有样本触发第 65 次换站，降幅不能归给中断抽样扩展。 | [论文图表对照](../alignment/output/pdf/LBS_comparison.pdf) · [5,040 条记录](../alignment/output/runs.csv) |
| [2　PROB 计数](../prob_counter/) | K=32 时，从正文连续计数改为算法 2 分模型累计，参考站序匹配数从 36/120 升至 120/120。参考站序来自历史样本，不能代表最优路径。 | [论文图表对照](../prob_counter/output/pdf/LBS_PTC.pdf) · [4,320 条记录](../prob_counter/output/runs.csv) · [结论](../prob_counter/output/results.md) |
| [3　链路核查](../link_validation/) | 固定算法 2。K=16 时 PROB 为 254.299 Mbps，DIST 为 254.526 Mbps。Fig.8 的 BER 超限概率仍有明显差异。 | [论文图表对照](../link_validation/output/pdf/LBS_link.pdf) · [7,200 条记录](../link_validation/output/runs.csv) · [失效概率核查](../link_validation/output/results.md) |
| [4　时机和目标站](../timing_analysis/) | 保持 PROB 站序，按 DIST 的前 N 次时刻触发，K=16、32 相对原 PROB 分别增加 0.2466、0.1761 Mbps。该对照使用事后日程。 | [240 组对照](../timing_analysis/output/pairs.csv) · [离线分析](../timing_analysis/output/results.md) · [交互图](../timing_analysis/output/routes.html) |

各轮正式种子分别为 961000、972000、983000 加 100 倍路线号及样本号。前三轮均比较 K=0、2、4、8、16、32，第四轮只比较 16 和 32。交互图请下载后在浏览器中打开。图 6–9 为从论文矢量图近似读出的 144 个目标，表 III 为 24 个原表值。图 5 用单例轨迹展示，未纳入逐点误差。

## 从仓库根目录验证

Linux 下使用 Python 3.11 或更高版本、NumPy、pypdf、Node.js 和 GNU sha256sum。使用本机 Python 环境或单独虚拟环境。统计复算不调用 MATLAB，不下载论文原文。临时副本在核验后自动清理。

```bash
python3 -m pip install numpy pypdf
python3 LBS_reproduction/verify_experiments.py
```

该命令先查验冻结版本及四轮文件清单，再复算开发门槛、计数轨迹、全路线统计、几何与链路损失分解及动态规划。复算时清空临时副本中的派生表，重新生成后逐项与归档比较。第四轮的 84 条日程还会和完整优化输出比对。

若已安装 MATLAB 和[原复现依赖](../README.md)，以下命令在独立进程中各重跑一个 R1 场景，逐字节核对采样结果，并复算六路线各首个种子的 84 条离线日程。跨平台浮点差异也会触发字节校验失败。

```bash
python3 LBS_reproduction/smoke_test.py
```

## 独立重跑一个阶段

任选一条命令。每次都会创建并打印新目录，保留前序阶段的归档作为回归参照，重新生成所选阶段的开发和正式样本。开发门槛通过后才运行正式批。并发数可改为 1。无需在原仓库清理文件或手动删除锁。

```bash
python3 LBS_reproduction/repeat_stage.py alignment --workers 2
python3 LBS_reproduction/repeat_stage.py prob_counter --workers 2
python3 LBS_reproduction/repeat_stage.py link_validation --workers 2
python3 LBS_reproduction/repeat_stage.py timing_analysis --workers 2
```

需要重建前三份 PDF 时，先安装 ReportLab 和 Droid Sans Fallback 字体，将环境变量 `LBS_PAPER_DIR` 设为已解压的 [arXiv v1 源文件](https://arxiv.org/src/2511.05195v1)绝对目录，包含 bare_adv.tex、IMM_probability.pdf 和图 6–9 的 PDF。设置该变量后重新运行所选阶段，或在该阶段的独立副本中运行 `python3 report.py`。原论文源包不随仓库分发。各阶段 paper 目录提供提取结果与来源校验值。

## 归档范围

- 原始 [155 项校验清单](../SHA256SUMS)和 lbs_handover 保持原样。四轮实验在独立子目录中引用该基线。请勿在 MATLAB 中对所有阶段一起执行 genpath，同名函数会互相遮蔽。
- [新增文件清单](experiments.sha256)校验四轮归档。各目录的 provenance 保存迁移前的代码锁，供追溯。当前目录的锁适配了仓库路径、启动脚本和文本末尾空行。历史原始记录的 raw.sha256 与 split.sha256 未改动。prob_counter 复核使用 recheck.py，避免把生成的 summary.csv 当成场景文件。
- 保存正式原始数据、开发门槛和复核所需轨迹。alignment 的前三次未通过开发检查和 link_validation 的第一版开发记录用于解释版本选择。省略重复压缩包、临时图像、非必要运行日志和可再生的中间轨迹。历史实验使用固定路网，动态规划允许预知未来，不能用作在线性能。
