# v1.3 直路融合实验操作指南

先读 motion_results/report.md 和 motion_plan.md。代码位于 dev 工作目录，旧实验记录保留。运行以下命令时请位于含 rescue.cc 的 `innovation/van3twin` 目录。使用 Python 3.11 及以上，保留断言，勿使用 -O。

## 1　无需 MATLAB 或仿真器的复核

在 Linux 中解压交付包后运行以下命令。

```bash
sha256sum -c motion_lbs/source.sha256
python3 motion_verify.py
```

完整交付包会检查 50 组雷达观测和状态摘要、四次投影均值、时间戳、概率归一化、输入流重建、各次仿真的精简事件及源帧授权、旧版回归、预算和全部配对结果。预期输出含 pilot 210 rows, 170 simulations OK，以及 confirm 和 stress 各 120 rows, 120 simulations OK。程序用临时目录重建估计，保留已有实验文件。仅有 Git 源码和结果表时会显示只检查表格的提示。重新计算 MATLAB 滤波本身需执行第 2 节的 MATLAB 命令。

- motion_results/pilot、confirm、stress 分别对应初试、8 dB 确认、12 dB 探索。runs.csv 为逐轮结果，summary.csv 为分组均值，deltas.csv 为同号差，pairs.csv 为配对差汇总。差值方向均为 EKF 减去对照。解码比例以百分点计差，look1_m 为 1 秒二维位置 RMSE。
- 仅 EKF 行的 ready_ticks、straight_ticks 和 imm_straight_ticks 有意义。前两者来自独立意图分类器，第三项为运动模型直行分量占优的次数。未按时完成的 deadline_margin_s 记 0。choices.csv 的 site_diff 是推荐站不同的报告数，site_diff_frames 是共同授权范围内首发站不同的源帧数，proposal_diff 是规划建议差异，最终授权由 RSU 决定。
- motion_raw/radar 的每个编号对应一份 _z.csv 原始观测和一份同号状态表。原始观测依次是秒、两角度（弧度）、距离（米）、径向速度（米/秒）。状态列定义见 motion_lbs/make_motion.m。motion_evidence/runs 包含各次精简事件、控制决策、输入读回和预算记录。交付时将 run-summary.json 的 input 换成相对路径，保留 packets.csv 原字节和摘要。

## 2　重新运行物理层仿真

请在新的工作副本操作。先按 README.md 配置 VaN3Twin、ns-3 导出库和编译依赖，设置 VAN3TWIN_NS、VAN3TWIN_U 和 VAN3TWIN_COMPAT。第三方库和编译产物不随包分发。建议保留原包作为对照，重跑前将副本中的 motion_evidence 改名为 motion_evidence_saved，使复核脚本使用本次生成的日志。已有 motion_raw/radar 时可以跳过 MATLAB，使用归档观测。若需重新生成观测，执行以下命令。

```bash
matlab -batch "addpath('motion_lbs'); make_motion; make_motion(111:140,{'variable'})"
```

每次重新生成会覆盖副本中的观测表。原测试使用 MATLAB R2026b，雷达随机种子为 610000 加运行号。对照 motion_results/observations.csv 识别版本引起的数值差异。仿真顺序如下。

```bash
set -e
python3 prepare.py
python3 build2.py
python3 motion_guard_test.py
python3 motion_inputs.py
export MOTION_WORKERS=6
python3 motion_run.py pilot
python3 motion_stats.py pilot
python3 motion_run.py confirm stress
python3 motion_stats.py confirm stress
python3 motion_diagnose.py
python3 motion_verify.py
```

每次运行先检查原 T7 第 56 号的精简事件哈希。初试通过后方可运行确认组。同目录已有运行时校验二进制、命令、传感输入和传播表摘要，版本不一致请使用新的工作副本。motion_guard_test.py 会故意给出过晚才能使用的观测，捕获仿真器的预期拒绝。motion_raw/runs 为本机实跑日志，motion_evidence/runs 只在分发包中提供。切勿将归档日志直接放入运行缓存。
