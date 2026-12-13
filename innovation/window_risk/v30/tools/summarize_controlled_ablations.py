#!/usr/bin/env python3
from pathlib import Path
from collections import defaultdict
import csv,json,sys,statistics,random
r=Path(__file__).resolve().parent.parent;o=r/'experiments/controlled'/sys.argv[1];rows=[];protocols=[]
for p in sorted(o.glob('*/per_scene_metrics.csv')):
 protocols.append(json.loads((p.parent/'protocol.json').read_text()))
 for x in csv.DictReader(p.open()):
  for k in list(x):
   if k not in {'dataset','regime','sceneHash','method'}:x[k]=float(x[k])
  rows.append(x)
assert len(rows)==216 and len(protocols)==2
assert protocols[0]['sourceRevision']==protocols[1]['sourceRevision']
assert all(p['enforceMeasuredDeadline'] is False for p in protocols)
key=lambda r:tuple(r[k] for k in ['dataset','regime','route','seed','method'])
assert len(set(map(key,rows)))==216
worlds=defaultdict(list)
for x in rows:
 worlds[key(x)[:-1]].append(x)
 assert abs(x['scheduledBits']-sum(x[k] for k in ['deliveredBits','crcLostBits','handoverLostBits','probeLostBits']))<1
 assert x['probeResourceFraction']<=.001+1e-10
assert len(worlds)==72
for q in worlds.values():assert len(q)==3 and len({x['sceneHash'] for x in q})==1
def contrast(rs,baseline,metric):
    base={key(r)[:-1]:r for r in rs if r['method']==baseline}
    delta=[]
    for r in rs:
        k=key(r)[:-1]
        if r['method']=='VALUE' and k in base:
            b=base[k];delta.append((r['dataset'],int(r['route']),r[metric]-b[metric]))
    if not delta:return None
    clusters=defaultdict(list)
    for dataset,route,v in delta:clusters[(dataset,route)].append(v)
    # Resample entire route clusters; retain all paired seeds and regimes.
    strata=defaultdict(list)
    for (dataset,route),v in sorted(clusters.items()):strata[dataset].append(statistics.mean(v))
    rng=random.Random(730117);boot=[]
    for _ in range(4000):
        sample=[]
        for values in strata.values():sample.extend(rng.choices(values,k=len(values)))
        boot.append(statistics.mean(sample))
    boot.sort();return {'difference':statistics.mean(v for _,_,v in delta),
       'ciLow':boot[99],'ciHigh':boot[3900],'pairedCases':len(delta),'routeClusters':len(clusters)}

comparisons=[]
for dataset in ['synthetic','osm','both']:
 for reg in ['nominal','margin6','sensor_bias','stress_pooled']:
  rs=[x for x in rows if (dataset=='both' or x['dataset']==dataset) and (x['regime']!='nominal' if reg=='stress_pooled' else x['regime']==reg)]
  for base in ['NO_EVIDENCE','NO_QUERY_VALUE']:
   for metric in ['throughputMbps','serviceOutageFraction','BER','handovers']:
    z=contrast(rs,base,metric);comparisons.append(dict(dataset=dataset,regime=reg,baseline=base,metric=metric,**z))
with (o/'paired_differences.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(comparisons[0]));w.writeheader();w.writerows(comparisons)
groups=defaultdict(list)
for x in rows:groups[(x['dataset'],x['regime'],x['method'])].append(x)
means=[]
for key,q in sorted(groups.items()):
 z=dict(zip(['dataset','regime','method'],key));z.update({k:statistics.mean(x[k] for x in q) for k in ['throughputMbps','BER','serviceOutageFraction','probeCount','probeResourceFraction','handovers']});means.append(z)
summary={'rows':216,'physicalWorlds':72,'fixedComputeSeconds':protocols[0]['fixedComputeSeconds'],
 'fixedReportDecisionSeconds':protocols[0]['fixedReportDecisionSeconds'],'measuredDeadlineEnforced':False,
 'scope':'Algorithm-module isolation with identical fixed external latency; never replaces the measured-deadline performance gate',
 'means':means,'comparisons':comparisons}
(o/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
lines=['# 固定计算时延的模块消融','', '与主实验共用72个物理世界；三个方法采用相同根计算和报告复核时延，排除执行先后导致的CPU超时波动。主实验的实测超时及原验收结论不变。','',
'| 条件 | VALUE减去对照 | 吞吐差 Mbps [95%道路聚类区间] | 未达标比例差 [95%区间] |','|---|---|---:|---:|']
for reg in ['nominal','margin6','sensor_bias','stress_pooled']:
 for base in ['NO_EVIDENCE','NO_QUERY_VALUE']:
  q={x['metric']:x for x in comparisons if x['dataset']=='both' and x['regime']==reg and x['baseline']==base}
  def fmt(metric):
   z=q[metric];return f"{z['difference']:+.6f} [{z['ciLow']:+.6f}, {z['ciHigh']:+.6f}]"
  lines.append(f"| {reg} | {base} | {fmt('throughputMbps')} | {fmt('serviceOutageFraction')} |")
lines+=['','这里固定的是输入给协议时钟的计算预算，实际CPU仍记录。该对照只用来分析算法模块；不据此宣布实测实时性能或启动全路线。']
(o/'RESULTS.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'rows':216,'contrasts':[x for x in comparisons if x['dataset']=='both' and x['regime']=='stress_pooled' and x['metric']=='throughputMbps']}))
