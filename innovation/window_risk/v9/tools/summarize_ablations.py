#!/usr/bin/env python3
from pathlib import Path
import csv,json,sys,statistics
r=Path(__file__).resolve().parent.parent;o=r/'experiments/pilot'/sys.argv[1]
s=json.loads((o/'summary.json').read_text());pairs=list(csv.DictReader((o/'ablations.csv').open()))
lines=['# 同预算消融','', '六种方法共享物理世界、源站报告、预算上限及资源账本；实际探测花费分别报告。', '',
'NO_EVIDENCE 关闭模型失配后的短期质量证据回退，其余规划和复核逻辑相同。',
'NO_QUERY_VALUE 以预测DIST切换前的固定时刻、DIST候选站请求观测，保留相同后验动作选择，去除按净信息收益选择测量的环节。',
'FIXED_PROBE 保留原固定门限基线，仍作为原性能验收的同预算比较方法。','',
'| 数据集 | 条件 | 方法 | 吞吐 Mbps | 未达标比例 | 平均探测数 | 实际探测占比 |',
'|---|---|---|---:|---:|---:|---:|']
for m in s['means']:
 if m['method'] not in {'VALUE','NO_EVIDENCE','NO_QUERY_VALUE','FIXED_PROBE'}:continue
 lines.append(f"| {m['dataset']} | {m['regime']} | {m['method']} | {m['throughputMbps']:.5f} | {m['serviceOutageFraction']:.6f} | {m['probeCount']:.3f} | {100*m['probeResourceFraction']:.5f}% |")
lines+=['','## 相同世界的差值','', '| 条件 | 消融对照 | VALUE吞吐差 Mbps [95%道路聚类区间] | VALUE未达标比例差 [95%区间] |','|---|---|---:|---:|']
for reg in ['nominal','margin6','sensor_bias','stress_pooled']:
 for b in ['NO_EVIDENCE','NO_QUERY_VALUE']:
  q={x['metric']:x for x in pairs if x['dataset']=='both' and x['regime']==reg and x['baseline']==b}
  if not q:continue
  def fmt(k):
   z=q[k];return f"{float(z['difference']):+.6f} [{float(z['ciLow']):+.6f}, {float(z['ciHigh']):+.6f}]"
  lines.append(f"| {reg} | {b} | {fmt('throughputMbps')} | {fmt('serviceOutageFraction')} |")
lines+=['','预算上限相同不表示实际花费相同；这里不将差异归因为单一模块，模块改变后测量时刻与后续轨迹也会变化。',
'710xxx为反复开发过的固定道路案例。本表不替代原性能门槛，也不作为独立新道路验证。']
(o/'ABLATIONS.md').write_text('\n'.join(lines)+'\n')
print('ABLATIONS_WRITTEN')
