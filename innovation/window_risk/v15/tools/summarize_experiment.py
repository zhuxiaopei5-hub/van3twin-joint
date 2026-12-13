#!/usr/bin/env python3
"""Paired, route-clustered descriptive inference on the fixed six-route suite."""
from pathlib import Path
from collections import defaultdict
import argparse,csv,json,math,random,statistics,hashlib

P=argparse.ArgumentParser();P.add_argument('run_id');P.add_argument('--phase',choices=['pilot','full'],default='pilot')
P.add_argument('--allow-partial',action='store_true');args=P.parse_args()
root=Path(__file__).resolve().parent.parent;out=root/'experiments'/args.phase/args.run_id
paths=sorted(out.glob('*/per_scene_metrics.csv'));assert paths,'No experiment rows'
rows=[];revisions=[]
for p in paths:
    with p.open() as f:
        for row in csv.DictReader(f):
            for k,v in list(row.items()):
                if k not in {'dataset','regime','method','sceneHash'}:row[k]=float(v)
            rows.append(row)
    revisions.append(json.loads((p.parent/'revision.json').read_text()))
assert all(r==revisions[0] for r in revisions)
key=lambda r:tuple(r[k] for k in ['dataset','regime','route','seed','method'])
assert len(set(map(key,rows)))==len(rows),'Duplicate runs'
byworld=defaultdict(list)
for r in rows:byworld[key(r)[:-1]].append(r)
for k,rs in byworld.items():
    assert len({r['sceneHash'] for r in rs})==1,'Unpaired physical worlds'
    assert all(abs(r['scheduledBits']-r['deliveredBits']-r['crcLostBits']-r['handoverLostBits']-r['probeLostBits'])<1 for r in rs)
method_sets=[json.loads((p.parent/'methods.json').read_text()) for p in paths]
assert all(m==method_sets[0] for m in method_sets)
methods=method_sets[0]
count=24 if args.phase=='pilot' else 240;expected=count*3*len(methods)
complete=len(rows)==expected and all({r['method'] for r in rs}==set(methods) and len(rs)==len(methods) for rs in byworld.values())
if not args.allow_partial:assert complete,(len(rows),expected)
numeric=['BER','throughputMbps','serviceOutageFraction','serviceOutageSeconds','windowP05Mbps',
         'handovers','probeCount','probeResourceFraction','probeLostBits','handoverLostBits','crcLostBits',
         'plannerCalls','plannerSeconds','plannerMaximumSeconds','deadlineMisses','executionSeconds',
         'longestPoorOrInterruptedSeconds','reportCalls','reportSeconds','reportMaximumSeconds','reportDeadlineMisses',
         'dispatchCalls','dispatchSeconds','dispatchMaximumSeconds','dispatchDeadlineMisses',
         'triggerCalls','triggerSeconds','triggerMaximumSeconds','triggerDeadlineMisses']
groups=defaultdict(list)
for r in rows:groups[(r['dataset'],r['regime'],r['method'])].append(r)
means=[]
for k,rs in sorted(groups.items()):
    row=dict(zip(['dataset','regime','method'],k));row['cases']=len(rs)
    row.update({m:statistics.mean(r[m] for r in rs) for m in numeric})
    row['pingpongCases']=sum(r['pingpong']>0 for r in rs);row['pingpongEvents']=sum(r['pingpong'] for r in rs)
    means.append(row)
def csvwrite(path,rs):
    if not rs:return
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
csvwrite(out/'means.csv',means)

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
 for regime in ['nominal','margin6','sensor_bias','stress_pooled']:
  rs=[r for r in rows if (dataset=='both' or r['dataset']==dataset) and
       (r['regime']!='nominal' if regime=='stress_pooled' else r['regime']==regime)]
  for base in [m for m in methods if m!='VALUE']:
   for metric in ['BER','throughputMbps','serviceOutageFraction','windowP05Mbps','handovers']:
    c=contrast(rs,base,metric)
    if c:comparisons.append(dict(dataset=dataset,regime=regime,baseline=base,metric=metric,**c))
csvwrite(out/'paired_differences.csv',comparisons)
csvwrite(out/'ablations.csv',[x for x in comparisons if x['baseline'] in {'NO_MAP'}])
lookup={(c['dataset'],c['regime'],c['baseline'],c['metric']):c for c in comparisons}
checks=[]
def check(name,passed,detail):checks.append(dict(name=name,passed=bool(passed),detail=detail))
check('complete_pairing',complete,{'rows':len(rows),'expectedRows':expected,'worlds':len(byworld)})
check('probe_budget',all(r['probeResourceFraction']<=.001+1e-10 for r in rows),
      {'maximumActualFraction':max(r['probeResourceFraction'] for r in rows)})
if complete:
 for dataset in ['synthetic','osm']:
  t=lookup[(dataset,'nominal','DIST','throughputMbps')];b=lookup[(dataset,'nominal','DIST','BER')]
  values=[r for r in rows if r['dataset']==dataset and r['regime']=='nominal']
  pp={m:sum(r['pingpong']>0 for r in values if r['method']==m) for m in ['DIST','VALUE']}
  check(dataset+'_nominal_throughput',t['ciLow']>=-.10,t)
  check(dataset+'_nominal_BER',b['ciHigh']<=1e-5,b)
  check(dataset+'_nominal_pingpong',pp['VALUE']<=pp['DIST'],pp)
 qualified=[]
 for regime in ['margin6','sensor_bias']:
  rs=[r for r in rows if r['regime']==regime];base=statistics.mean(r['serviceOutageFraction'] for r in rs if r['method']=='DIST')
  val=statistics.mean(r['serviceOutageFraction'] for r in rs if r['method']=='VALUE')
  reduction=(base-val)/base if base>0 else 0
  c=lookup[('both',regime,'DIST','throughputMbps')];passed=reduction>=.20 and c['ciLow']>0
  qualified.append(passed);check(regime+'_stress_benefit',passed,{'outageRelativeReduction':reduction,'throughputContrast':c})
 check('two_stress_families',sum(qualified)>=2,{'qualified':sum(qualified),'required':2})
 t=lookup[('both','stress_pooled','FIXED_PROBE','throughputMbps')]
 o=lookup[('both','stress_pooled','FIXED_PROBE','serviceOutageFraction')]
 strong=(t['ciLow']>0 and o['difference']<=0) or (o['ciHigh']<0 and t['ciLow']>=-.1)
 check('matched_budget_comparator',strong,{'throughput':t,'outage':o})
passed=complete and all(c['passed'] for c in checks)
summary={'phase':args.phase,'runId':args.run_id,'complete':complete,'rows':len(rows),'physicalWorlds':len(byworld),
 'baseScenes':count,'methods':methods,'sourceRevision':revisions[0],'passed':passed,'checks':checks,
 'statisticalScope':'paired descriptive comparisons on six fixed roads per dataset; route-cluster bootstrap, not new-road generalization',
 'inference':'95% percentile CI over route clusters, stratified by dataset; same seeds and perturbations per policy',
 'observationAssumptions':'Common delayed serving quality reports consume reserved UL PRB-symbols; only optional neighbour pilots remove complete DL transport blocks',
 'means':means}
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
if args.phase=='pilot':(out/'gate.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
lines=[f'# {args.phase} {args.run_id} 配对实验','',f'完成状态：{complete}；验收通过：{passed}；记录 {len(rows)}/{expected}。','',
 '## 主要结果','', '| 场景 | 条件 | 方法 | 吞吐 Mbps | BER | 服务未达标比例 | 平均切换 | 乒乓案例 | 平均探测 |',
 '|---|---|---|---:|---:|---:|---:|---:|---:|']
for r in means:
 lines.append(f"| {r['dataset']} | {r['regime']} | {r['method']} | {r['throughputMbps']:.6f} | {r['BER']:.5g} | {r['serviceOutageFraction']:.5f} | {r['handovers']:.3f} | {r['pingpongCases']}/{r['cases']} | {r['probeCount']:.3f} |")
lines+=['','## 固定验收门槛','']
for c in checks:lines.append(f"- {'通过' if c['passed'] else '未通过'}：{c['name']}。{json.dumps(c['detail'],ensure_ascii=False)}")
lines+=['','所有额外探测按丢失的完整PDSCH包计费；源站报告为明确的新增共享观测假设，在已保留的UL时隙收费并计入报告延迟。',
 '100ms完整窗口按固定容量80%的目标统计服务未达标；尾部窗口单独保留，完整墙钟吞吐始终包含尾部。',
 '这里是期望CRC交付与既有信道/雷达模型上的算法仿真，不将局部模型证据称为任意道路安全定理。',
 '该脚本只按既定门槛生成gate.json；全路线入口会核对其通过状态和当前源码摘要。']
(out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'phase':args.phase,'complete':complete,'rows':len(rows),'passed':passed,
 'checks':checks,'means':means},ensure_ascii=False,indent=2))
