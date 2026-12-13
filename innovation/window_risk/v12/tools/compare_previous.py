#!/usr/bin/env python3
from pathlib import Path
import csv,json,sys,statistics
root=Path(__file__).resolve().parent.parent;run=sys.argv[1];out=root/'experiments/pilot'/run
ref=json.loads((root/'reference_previous.json').read_text());previous=ref['previousRun'];oldroot=root/ref['project']/'experiments/pilot'/previous;rows=[];delta=0
for p in out.glob('*/per_scene_metrics.csv'):
    old={tuple(x[k] for k in ['dataset','regime','route','seed','method']):x for x in csv.DictReader((oldroot/p.parent.name/p.name).open())}
    for x in csv.DictReader(p.open()):
        key=tuple(x[k] for k in ['dataset','regime','route','seed','method'])
        if key not in old:continue
        b=old[key]
        if x['method']!='VALUE':
            for k in ['BER','throughputMbps','handovers','pingpong']:delta=max(delta,abs(float(x[k])-float(b[k])))
            continue
        row={k:x[k] for k in ['dataset','regime','route','seed']}
        for k in ['throughputMbps','BER','serviceOutageFraction','pingpong','handovers','longestPoorOrInterruptedSeconds']:
            row[k+'_before']=float(b[k]);row[k+'_after']=float(x[k]);row[k+'_difference']=float(x[k])-float(b[k])
        rows.append(row)
assert delta<1e-8,delta
with (out/f'versus_{previous}.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
summary=[]
for dataset in ['synthetic','osm']:
 for regime in ['nominal','margin6','sensor_bias']:
    q=[r for r in rows if r['dataset']==dataset and r['regime']==regime]
    r={'dataset':dataset,'regime':regime,'cases':len(q),'beforePingpongCases':sum(x['pingpong_before']>0 for x in q),'afterPingpongCases':sum(x['pingpong_after']>0 for x in q)}
    for k in ['throughputMbps','BER','serviceOutageFraction','longestPoorOrInterruptedSeconds']:
        for suffix in ['before','after','difference']:r[k+'_'+suffix]=statistics.mean(x[k+'_'+suffix] for x in q)
    summary.append(r)
(out/f'versus_{previous}.json').write_text(json.dumps({'unchangedComparatorMaximumDelta':delta,'groups':summary},indent=2)+'\n')
print(json.dumps({'unchangedComparatorMaximumDelta':delta,'groups':summary},ensure_ascii=False))
