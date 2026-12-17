# 用 PROB 提出目标，再按预计净收益决定何时切换

[六路线结果](results/REPORT.md) · [预设验收条件](protocol.md) · [决策代码](timing_step.m) · [逐场景记录](results/test_runs.csv)

这是在深圳宝安 35 GHz OSM 路网上运行的 MATLAB 创新实验。复用仓库的 [LBS 仿真输入](../../LBS_reproduction/) 和上一轮链路核查版本的本地 PROB、DIST。原复现目录和物理层参数保持不变。本目录评估固定路网上的新随机信道，未运行 VaN3Twin、实车测量或新的三维射线追踪。

## 如何选择服务站

1. 雷达每 20 ms 采集四次观测。沿用六维跟踪器和算法 2 分模型累计计数，达到 K 且目标有效时得到 PROB 候选。按最近一次确认更新候选，超过 75 个可决策块未刷新即丢弃。换站后重置跟踪器和候选。
2. 仅在块首决策。用雷达估计的位置和航向，按场景速度 14 m/s 做恒速外推。16 个预测点覆盖 0 到 1.5 s，间隔 100 ms。以最近历史网格的解码损失为基础，叠加上个块的九站带噪码本测量所给出的短时风险。测量来自仿真，假设每个周期可获得全站报告，不另计反馈开销。
3. 允许距离计数达到 K 的备选站参与。它需要在前方、比当前站近至少约 3 m、按 1 s 外推距离最近，且最近测量至少 7 dB。它可能成为中间站，也可能就是最终目标。每次重新评估，不预知车辆最终要去的站。
4. 以毫秒等效满速传输损失比较留站与切换。仅在净收益为正时执行最高分动作，否则等待下一个块。完成一次切换后保护 0.4 s。

令 $h_i=0.1i$ 秒，$i=0,\ldots,15$。设 $A_g$ 为站 $g$ 的历史损失率，$s_g$ 为上一块带噪码本 SNR（dB）。预测损失用下式估算。

$$
L_g=100\sum_{i=0}^{15}\min\left(1,A_g(\hat x_i)+\frac{0.045\exp(-h_i/0.22)}{1+\exp((s_g-8)/1.8)}\right).
$$

一般候选的净收益为 $L_{\rm serving}-L_g-16.5$。若 PROB 目标在前方且 1 s 后预计近 3 m 以上，则把换站视为早晚要付的共同成本，按立即切换和延后之间的损失差决策。前 600 ms 的预测损失若多出 1 ms 以上则延后。若两者相差不足 1 ms，且目标已近 3 m 以上、测量高于 8 dB，赋予至少 0.1 ms 的切换倾向。备选站单独触发时始终扣费。以上都是本实验的启发式设定。

16.5 ms 是固定惩罚近似值。历史建图批 120 个场景各取前五次中断抽样，按块首触发、5 ms 准备及整块 PDSCH 重新计算，平均物理中断 18.138 ms，平均等效损失 16.725 ms。仿真打分时始终使用逐次实际抽样，5 ms 准备期旧站继续发送。测量和建图的额外成本未纳入。

## 对照和数据

- PROB 直接执行分模型计数结果。DIST 依据三维距离和连续计数触发。两者共享同一场景和按切换序号抽取的中断。phase 只将已确认候选交给块首执行器，含保护期。direct 加入预测和延后，online 再加入距离备选。noSS 是在主方案锁定后增加的诊断，关闭测量修正和相关门限，保留历史图、雷达和初始接入。它不参与验收。
- 983 批的 120 个历史场景来自同一路网。按几何波束得到九站 SNR，使用普通下行、特殊时隙及 SSB 重叠资源的传输块大小和出现次数加权合并 BLER，先在各位置跨种子平均，再按 2 m 网格合并。atlas.csv 每行包含网格内平均二维坐标和九站损失率，无路线号或时间列。建图使用历史真实位置，部署决策只查询雷达外推位置。原始基线未使用这张图。
- 983 批中每路第 1、4 个样本只用于程序回归。984 批每路 3 个开发样本，991 批每路 20 个正式样本。种子为批号乘 1000 加路线号乘 100 加样本号。K=16、32 复用同一组信道。route=0 表示六路等权平均。每个区间按路线分层、层内配对有放回抽样 5000 次，取 2.5% 和 97.5% 分位，未校正多重比较。
- 吞吐单位为 Mbps，按全程墙钟时间计算。每行 Mbps + gap（中断损失）+ crc（解码损失）= 255.2544。BER 按实际发送比特加权。out2 和 out3 为 BER 分别超过 0.01、0.001 的发送比特占比，单位为百分数。count、pp 分别为完成切换数、1.5 s 内回切数。extra 仅标识通过备选分支触发的次数。triggers 为秒。paired 文件均按前者减后者计算。

## 核验与重跑

在本目录运行。仅复算表格需要 Python 3 和 NumPy，验证时使用 NumPy 2.3.5。MATLAB 使用 R2026b，复用仓库内射线缓存和 NR 查表。验证脚本在临时目录内重算统计，不改动原有结果。

```bash
python3 verify_results.py
(cd ../../LBS_reproduction && sha256sum --quiet -c SHA256SUMS)
matlab -singleCompThread -nojvm -nodisplay -batch "addpath('tools'); causality_test; cost_check"
```

完整重跑建议在新的仓库副本中执行，以下命令会写入 results。并发数 3 可按内存调整，完整的单场景文件会被跳过。gate.lock 固定正式测试前的代码、建图文件和开发批结果。如果开发批文件因工具版本产生字节差异，先检查差异，保留原始锁文件。仅复跑正式批时可沿用归档的锁与开发结果，并把 results/dev_runs.csv 复制为 dev/s_all.csv 供评估程序核对种子。勿将这个汇总文件与开发批逐场景文件混用。

```bash
set -e
export OPENBLAS_NUM_THREADS=1
bash run.sh pilot 3
bash run.sh dev 3
python3 evaluate.py dev
bash run.sh test 3
python3 evaluate.py test
bash tools/no_ss.sh 3
python3 ablation.py
python3 tables.py
python3 plot_results.py
```

可选地独立重建历史图，输出写在 survey，不覆盖正式输入。

```bash
matlab -singleCompThread -nojvm -nodisplay -batch "addpath('tools'); build_survey(1,1)"
python3 fit_atlas.py survey survey survey/rebuilt.csv
cmp atlas.csv survey/rebuilt.csv
```
