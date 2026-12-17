# LBS 论文复现

对应论文 [Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks](https://arxiv.org/abs/2511.05195)。本目录收录独立重建的 MATLAB 实现、合成街谷和深圳宝安 OSM 地图、物理层标定表、射线缓存、配对所需的六维对照检查点及主要结果。

## 最近四轮复现实验

[实验结果、逐点对照和重跑指南](reports/experiments.md) · [离线复核脚本](verify_experiments.py)

1. [alignment](alignment/) 修正 A3 滤波、中断抽样和 PROB 候选站映射。
2. [prob_counter](prob_counter/) 对比正文连续计数、算法 2 分模型累计和有效累计。
3. [link_validation](link_validation/) 核查 Fig.8 失效概率、波束和吞吐排序。
4. [timing_analysis](timing_analysis/) 区分触发时机和目标站选择的影响。

下文及 `lbs_handover/` 对应原冻结版本。四轮实验独立保存，在线联合决策位于 [innovation/link_timing](../innovation/link_timing/)。

## 怎样读代码

| 研究内容 | 文件 |
|---|---|
| 论文六维三模型、四次观测块更新 | [paper_imm_ekf.m](lbs_handover/L2_tracking/paper_imm_ekf.m) |
| 几何扩展与意图判别 | [six_geom_ekf.m](lbs_handover/L2_tracking/six_geom_ekf.m) · [six_intent.m](lbs_handover/L2_tracking/six_intent.m) |
| 宝安六条路线、九个仿真站点 | [build_osm_scenario.m](lbs_handover/common/build_osm_scenario.m) · [地图数据](lbs_handover/data/) |
| NR 吞吐和资源口径 | [THROUGHPUT_ALIGNMENT.md](lbs_handover/THROUGHPUT_ALIGNMENT.md) |
| 结果核对 | [论文对照表](reports/paper_comparison.csv) · [主配置逐例记录](reports/main_profile_all_cases.csv) |

原式方法为 `original`，距离基线为 `DIST`，工程改进组合为 `full`。窗口风险方法在 [创新目录](../innovation/window_risk/)。地图来源为 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，地图数据采用 ODbL。

## 快速检查

在仓库根目录运行。实验环境为 MATLAB R2026b，使用 5G Toolbox、Communications Toolbox 和 Linux 的 sha256sum。

```bash
cd LBS_reproduction/lbs_handover
matlab -nojvm -nodisplay -batch "addpath('common','tests','L1_interruption','L2_tracking','L3_link'); run('tests/test_paper_block.m'); run('tests/test_six_global.m'); run('tests/test_paper_reconstruction.m'); test_throughput_profiles()"
```

## 重新运行

在独立副本中以 `LBS_reproduction/lbs_handover` 为 MATLAB 当前目录。保留默认种子数和两套场景，按顺序执行。完整路线计算耗时较长。

```matlab
run_paper_validation
run_paper_routes
run_target_validation
run_target_experiment
run_resource_validation
run_resource_experiment
run_throughput_experiment
```

原式路线会读取已附的两套六维基线检查点。若需重算几何基线，另用干净实验目录运行 `run_six_validation` 和 `run_six_routes`，避免续跑旧检查点。目标修复依赖原式路线，资源消融依赖目标修复，吞吐重放依赖资源消融。各阶段有版本校验。重跑会写入 results 系列目录，历史汇总放在独立的 [reports](reports/) 下。

## 版本与引用

[SHA256SUMS](SHA256SUMS) 固定了 LBS-REPRO-20261206-v1 的 155 份代码、文档和资产。在本目录执行 `sha256sum -c SHA256SUMS` 可核对原始字节。冻结文档中的原机路径仅作出处记录，使用当前目录的相对路径。未上传整份历史归档、日志及所有可重新生成的中间结果。创新目录通过相对链接引用这一套冻结文件，开发时请在创新子目录修改算法。
