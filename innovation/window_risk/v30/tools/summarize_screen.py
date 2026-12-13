"""Pair a saved-world screen with cached v13; never issue a promotion gate."""
from pathlib import Path
from collections import defaultdict
import csv, json, statistics, sys, hashlib

root=Path(__file__).resolve().parent.parent
run=sys.argv[1] if len(sys.argv)>1 else 'v21_screen01'
out=root/'experiments/screen'/run
protocol=json.loads((out/'protocol.json').read_text())
if isinstance(protocol['routes'],(int,float)):protocol['routes']=[int(protocol['routes'])]
def load(p):
    result=[]
    for r in csv.DictReader(p.open()):
        result.append({k:(v if k in {'dataset','regime','method','sceneHash'} else float(v)) for k,v in r.items()})
    return result
rows=load(out/'per_scene_metrics.csv')
key=lambda r:(r['dataset'],r['regime'],int(r['route']),int(r['seed']))
worlds={key(r):r['sceneHash'] for r in rows}
base=Path(__file__).resolve().parents[2]/'v13/experiments/pilot/v13'
for dataset in ['synthetic','osm']:
    for r in load(base/f'{dataset}_r123456/per_scene_metrics.csv'):
        if key(r) in worlds and r['method'] in {'DIST','full','VALUE'}:
            assert r['sceneHash']==worlds[key(r)],'Physical world mismatch'
            if r['method']=='VALUE':r['method']='V13'
            rows.append(r)
seen=set()
for r in rows:
    k=(*key(r),r['method']);assert k not in seen;seen.add(k)
    assert abs(r['scheduledBits']-r['deliveredBits']-r['crcLostBits']-r['handoverLostBits']-r['probeLostBits'])<1
    assert r['probeResourceFraction']<=.001+1e-10
by=defaultdict(list)
for r in rows:by[(r['dataset'],r['regime'],r['method'])].append(r)
metrics=['throughputMbps','BER','serviceOutageFraction','windowP05Mbps','handovers','pingpong','probeCount','probeResourceFraction']
means=[]
for (d,g,m),rr in sorted(by.items()):
    means.append(dict(dataset=d,regime=g,method=m,cases=len(rr),**{f:statistics.mean(r[f] for r in rr) for f in metrics}))
methods=protocol['methods']+['DIST','full','V13'];contrasts=[]
for regime in ['nominal','margin6','sensor_bias','stress_pooled']:
    rr=[r for r in rows if (r['regime']!='nominal' if regime=='stress_pooled' else r['regime']==regime)]
    value={key(r):r for r in rr if r['method']=='VALUE'}
    for method in methods:
        if method=='VALUE':continue
        paired=[(value[key(r)],r) for r in rr if r['method']==method and key(r) in value]
        if not paired:continue
        c=dict(regime=regime,baseline=method,pairs=len(paired))
        for metric in metrics:c[metric+'Difference']=statistics.mean(a[metric]-b[metric] for a,b in paired)
        c['outageRelativeReduction']=1-statistics.mean(a['serviceOutageFraction'] for a,b in paired)/max(1e-15,statistics.mean(b['serviceOutageFraction'] for a,b in paired))
        contrasts.append(c)
for name,rs in [('means.csv',means),('contrasts.csv',contrasts),('paired_with_v13.csv',rows)]:
    if name=='paired_with_v13.csv':
        fields=['dataset','regime','route','seed','sceneHash','method']+metrics
        rs=[{k:r[k] for k in fields} for r in rs]
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
expected=2*len(protocol['routes'])*3*len(protocol['methods'])
actual=sum(r['method'] in protocol['methods'] for r in rows)
assert actual==expected,(actual,expected)
summary={'runId':run,'complete':True,'newMethodRows':actual,'physicalWorlds':len(worlds),'sourceRevision':protocol['sourceRevision'],
 'screenOnly':True,'fullRouteEligible':False,'originalAcceptanceUnchanged':True,'reserved910SeedsUsed':False,
 'scope':'First development seed on each predeclared route; three regimes; same saved worlds and charged protocol. Cached historical v13 is separate from same-worker ablations.',
 'contrasts':contrasts,'means':means,'maximumProbeFraction':max(r['probeResourceFraction'] for r in rows),
 'newPlannerDeadlineMisses':sum(r['deadlineMisses'] for r in rows if r['method'] in protocol['methods'])}
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
lines=[f'# {run} 固定开发案例配对筛选','',f'新运行 {actual} 条，{len(worlds)} 个物理世界；路线 {protocol["routes"]}，每条取第一个开发种子。三种条件全部保留。',
 '','这不是原72世界完整开发验收，也没有使用910xxx。历史V13结果与本轮同进程消融分开命名；下表为案例等权均值。',
 '','| 条件 | 对照 | 配对数 | 吞吐差 Mbps | 未达标比例相对下降 |','|---|---|---:|---:|---:|']
for c in contrasts:lines.append(f'| {c["regime"]} | {c["baseline"]} | {c["pairs"]} | {c["throughputMbpsDifference"]:+.6f} | {100*c["outageRelativeReduction"]:+.2f}% |')
lines+=['','LEGACY_VALUE在同一进程中恢复旧估值和旧模型；NO_POOL_FIX只恢复质量排序前的过早候选截断，其他设置与VALUE一致。全部方式保留同样的固定时延、预算和超时拒绝规则。',
 '','可接受性仍按原门槛：常规吞吐区间下界≥−0.1Mbps、BER区间上界≤1e−5、乒乓不增加；两类压力未达标比例均下降≥20%且吞吐差区间下界>0；同预算对照通过。小样本筛选不产生正式通过结论。']
(out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'run':run,'rows':actual,'maximumProbeFraction':summary['maximumProbeFraction'],'vsV13':[c for c in contrasts if c['baseline']=='V13']},ensure_ascii=False))
