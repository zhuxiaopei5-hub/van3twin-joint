# 深圳宝安 · Blender 三维场景与 Sionna RT

基于 [LBS 的宝安地图](../../LBS_reproduction/lbs_handover/data/) 和 [六条路线与九个站点](../../LBS_reproduction/lbs_handover/common/build_osm_scenario.m) 构建的静态传播场景。蓝色编号表示 LBS 仿真站点，橙色线表示六条路线的并集。站号引线只为方便阅读，射线计算取原站点坐标。

![宝安体育场及周边街区](previews/baoan.png)

[Blender 工程](blender/baoan.blend) · [俯视图](previews/plan.png) · [逐栋高度和来源](inputs/buildings.csv) · [RT 场景](rt/scene.xml) · [逐链路数据](results/channels.csv)

六条车辆路线的加减速、转弯和逐包下载实验见 [SUMO 与 VaN3Twin 联合仿真](sumo_joint/README.md) 和 [交互回放](sumo_joint/replay.html)。下文保留原固定速度的静态传播基准。

## 打开与复核

在本目录执行。当前工作站已在仓库旁的 baoan_env 中准备 Blender 和 Python 运行环境，脚本自动查找。仅核对随附结果需要 Python 3 标准库。

```bash
./run.sh open
./run.sh check
```

在 Blender 大纲中可分别开关 05 站点和 06 轨迹集合，也可单独隐藏某条路线。Overview、Junction 和 Plan 分别为全景、路口和俯视相机。按数字键盘 0 切换相机视图。物理天线坐标见 TX01 至 TX09 空物体。树木、窗带、路宽和路面标线均为可视化近似。

## 从地图重新生成

已验证 Linux x86-64、Blender 4.5.17 LTS、Python 3.12、Sionna RT 2.2.1、Mitsuba 3.9.1、LLVM 21 CPU 后端。新机器需要相应版本 Blender 和可用 LLVM，图表默认用 Noto Sans CJK，可设置 BAOAN_FONT 指向中文字体。下列命令会覆盖本目录同名输出，请在副本执行。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export BAOAN_PYTHON="$PWD/.venv/bin/python"
export BLENDER_BIN="$(command -v blender)"
./run.sh all
```

1. [export_lbs.m](scripts/export_lbs.m) 已从 MATLAB R2026b 的冻结函数导出 [lbs.json](inputs/lbs.json)。常规重建直接使用它。若调整了 LBS 路线，可先执行 `matlab -nojvm -nodisplay -batch "addpath('scripts'); export_lbs"`。本版核验针对原六条路线与九站。
2. `./run.sh model` 读取 OSM、二维地图和轨迹，生成 [几何输入](inputs/geometry.json)，再用 Blender 网格构建封闭体并检查法线。模型与物理导出都使用米为单位，X 向东，Y 向北，Z 向上，原点为北纬 22.5605°、东经 113.878°。
3. `./run.sh render` 通过 Cycles 生成两张视图。植物、立面装饰、道路色块、站点和车迹不进入 RT 网格。
4. `./run.sh rt` 重新打开已保存的 .blend 文件，抽取带 rf 标记的地面和竖直等截面建筑。按高度分层合并裙房和塔楼，剔除内部面，保留场馆内孔。导出二进制 PLY 和 scene.xml，按三个频段求解并画图。移动或修改模型时应同步更新输入与检查项，导出器仅支持本项目的水平平顶拉伸体。
5. [verify.py](verify.py) 比对地图、模型、网格与结果摘要，检查坐标、链路唯一性、时延下界和路径功率。运行记录见 [地图](results/map_check.json)、[网格](results/export.json) 和 [射线](results/rt_check.json)。

## 几何与传播假设

- 原始 43 个建筑轮廓排除了两座地下站和一处开放雨棚。补入原始 OSM 内含内环的宝安体育场和副场，共 42 个地面建筑体。2 个高度来自 OSM 高度标签，30 个按层数及每层 3.2 m 换算，10 个沿用 15 m 默认值。三维范围取东西 940 m、南北 840 m，包含部分越过原始下载框的建筑，边缘裁切见 clipped 字段。边缘之外的建筑缺失会影响远距离路径。
- [轨迹函数](../../LBS_reproduction/lbs_handover/common/route_trajectory.m) 使用 14 m/s、12 m 转弯半径及 40 s 截止。按 0.1 s 采样并保留终点，共 2,023 个路线时刻、975 个去重位置。与原 LBS 20 ms 滤波周期分开。路线 5 和 6 在 40 s 截止。九个仿真站点均在建筑外，接收高度固定为 1.5 m。
- 三个频段共享同一组站点与单元垂直极化全向天线。5.29、5.89 GHz 对应现有 VaN3Twin 实验频率，35 GHz 对应 LBS。站址沿用 LBS，尚未进行 WiFi AP、PC5 RSU 的部署优化或实测标定。建筑使用 ITU 混凝土，平地统一采用沥青混凝土，材料厚度参数均为 0.2 m。
- 沿用直路实验的 10,000 次发射采样、3 阶上限与种子 42。仅计算直达和镜面反射，不含绕射、折射、漫反射、动态车辆、实际阵列波束和时变交通。在三种频率上分别计算传播增益。相同几何与求解开关导致三组路径可见性计数一致。并行求解中的浮点数及路径顺序可能变化。

## 结果怎样读

[channels.csv](results/channels.csv) 每行由 route、time_s、frequency_hz 和 site 唯一确定。每个频段 18,207 条记录，含 12,288 条直视、3,808 条仅反射、2,111 条未解析出路径。无路径时增益和时延留空，不作为实测中断或零损耗。每个路线时刻至少有一个可见站。对 26,325 个去重位置、站点与频率组合，独立三维线段与建筑棱柱判定和 RT 的 LOS 标志一致。这验证同一几何下的计算，不能替代现场测量。

`incoherent_gain_db` 为 10 log10(Σ |aᵢ|²)，`first_delay_s` 为最早有效路径的传播时间。这里没有计算直路回放所用的频带内相干增益，也未生成 WiFi 站间链路、PC5 双向控制链路和协议栈节点映射。不要直接覆盖 [VaN3Twin 原信道表](../van3twin/input/channels.csv)。

## 路线 6 的一次建筑遮挡

![六号站和九号站的传播路径](previews/route6.png)

35 GHz 下，6 号站从 37.0 s 的直视变为 37.1 s 的遮挡。38.0 s 时，6 号站有 6 条反射路径，非相干增益约 −113.21 dB。9 号站仍有直达路径，13 条有效路径的总增益约 −86.42 dB。两站距离不同，两者差值不能单独归因于建筑遮挡。图中只画每站功率最强路径的水平投影。[19 条路径三维顶点](results/rays_r6.json) 和 [矢量图](previews/route6.svg) 可用于核对。此例没有运行选站算法。

地图与衍生地理数据来自 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。原始 OSM 数据保存在 [baoan.osm](../../LBS_reproduction/lbs_handover/data/baoan.osm)。
