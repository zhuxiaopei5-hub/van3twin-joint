# 窗口风险与邻站探测实验

每个版本保留独立的 MATLAB 入口、src、tests、标定输入和相应分析工具。各版本的 reference/lbs_handover 都是指向 [冻结复现代码](../../LBS_reproduction/lbs_handover/) 的相对链接。不要混合多个版本的 MATLAB 搜索路径，切换版本时开启新的 MATLAB 会话。

| 版本 | 内容 | 用途 |
|---|---|---|
| [v9](v9/) · [v12](v12/) | 邻站观测和报告后重规划 | 历史对照 |
| [v13](v13/) | 显式窗口风险计价 | 开发基线，报告主结果使用此版 |
| [v13_m1](v13_m1/) | 查表加速和消融修正 | 维护与等价性回归 |
| [v15](v15/) | 地图辅助候选 | 对照研究 |
| [v29](v29/) | 低裕量收益校正 | 完整开发集，未通过原性能门槛 |
| [v30](v30/) · [v31](v31/) | 候选池与延续价值 | 小规模筛选 |
| [v32](v32/) | 限制历史报告的复用时长 | 定点回归，未完成全开发集 |

## 从 v13 开始

在仓库根目录执行。环境与 LBS 复现相同，先通过接口、DIST 一致性及未来信息隔离测试。

```bash
cd innovation/window_risk/v13
matlab -nojvm -nodisplay -batch "run_innovation_validation"
```

以下命令会重新跑两类场景的开发实验。建议每次使用新编号，在同一版本内保持两个场景编号一致。若要运行历史筛选脚本，使用下例的 v13 编号生成其所需的物理世界。v32 的定点检查还需要在 v29 下以 v29_dev01 为编号重建两组世界。

```bash
matlab -nojvm -nodisplay -batch "run_innovation_pilot('v13','synthetic'); run_innovation_pilot('v13','osm')"
python3 tools/summarize_experiment.py v13
python3 tools/verify_implementation.py v13
```

- [历史汇总](v13/published/pilot/v13/) 保存在 published 下，包含逐场景结果和门槛记录。新运行写入 experiments，原始世界、追踪记录与检查点按需生成。完整 verify_implementation 需要本轮生成的世界文件。
- `run_innovation_full` 只接受同一源码通过开发门槛后的结果。仓库没有将失败或仅筛选的候选晋升为确认实验。
- 仓库根目录的 `python3 verify.py` 可以离线核验已有记录，不启动新仿真。
