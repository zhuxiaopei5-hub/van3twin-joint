# LBS 感知辅助切换与 VaN3Twin 车路协同实验

仓库包含两个实验目录。要对照原论文，请从复现目录开始。要继续开发，按研究任务选择创新目录中的 MATLAB、VaN3Twin 或宝安三维场景工程。

| 任务 | 代码入口 | 结果入口 |
|---|---|---|
| LBS 论文复现与工程对照 | [LBS_reproduction](LBS_reproduction/) | [K=16 主表](LBS_reproduction/reports/main_results_k16.csv) · [结果说明](LBS_reproduction/reports/RESULTS_SUMMARY.md) |
| 邻站探测、报告后重规划和窗口风险 | [innovation/window_risk](innovation/window_risk/) | [v13 配对结果](innovation/window_risk/v13/published/pilot/v13/paired_differences.csv) · [v29 验收](innovation/window_risk/v29/published/pilot/v29_dev01/gate.json) |
| VaN3Twin 限时交付和运动预测 | [innovation/van3twin](innovation/van3twin/) | [v1.3 直路联合实验](innovation/van3twin/motion_results/report.md) |
| 宝安三维场景与射线追踪 | [innovation/baoan_digital_twin](innovation/baoan_digital_twin/) | [三维全景](innovation/baoan_digital_twin/previews/baoan.png) · [路线 6 遮挡示例](innovation/baoan_digital_twin/previews/route6.png) |

## 快速核验

建议使用 Linux 和 Git 克隆，保留相对符号链接。使用 Python 3.11 或更高版本，执行以下命令无需安装 MATLAB 或 ns-3。

```bash
python3 verify.py
```

脚本校验 LBS 冻结文件、重新聚合 K=16 主表、核对创新版本与场景配对，再调用 VaN3Twin 的四套离线核验。最后显示 `All repository checks passed.` 表示历史记录一致。窗口实验的 `performance gate = False` 表示该版本未达到预设性能门槛。两项检查的含义不同。

## 从旧版本迁移

原仓库根目录下的仿真程序、输入、证据和结果一起移入 [innovation/van3twin](innovation/van3twin/)。例如原来的 `python3 motion_verify.py` 请先在仓库根目录执行 `cd innovation/van3twin`。本机配置 `paths_local.py` 放在该子目录，仍由 Git 忽略。工作站上的第三方库、编译产物和大体积逐包日志保留在本地。

[创新实验导航](innovation/README.md) 说明各版本的关系。NR 复现与 VaN3Twin 分别使用独立的仿真口径，不能直接比较两个平台的 Mbps 数值。
