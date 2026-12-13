#!/usr/bin/env python3
"""Decompose goodput loss using the same exclusive TB ledger as the trial."""
from pathlib import Path
from collections import defaultdict
import csv,sys,statistics,json
root=Path(__file__).resolve().parent.parent;run_id=sys.argv[1];out=root/'experiments/pilot'/run_id
groups=defaultdict(list);cpu=[]
for path in out.glob('*/per_scene_metrics.csv'):
    for row in csv.DictReader(path.open()):
        t=float(row['wallSeconds']);value={k:float(row[k])/t/1e6 for k in ['scheduledBits','deliveredBits','crcLostBits','handoverLostBits','probeLostBits']}
        assert abs(value['scheduledBits']-sum(value[k] for k in ['deliveredBits','crcLostBits','handoverLostBits','probeLostBits']))<1e-8
        groups[tuple(row[k] for k in ['dataset','regime','method'])].append(value)
        if row['method']=='VALUE':cpu.append(row)
rows=[]
mapping={'scheduledBits':'capacityMbps','deliveredBits':'throughputMbps','crcLostBits':'crcLossMbps','handoverLostBits':'handoverLossMbps','probeLostBits':'probeLossMbps'}
for key,values in sorted(groups.items()):
    row=dict(zip(['dataset','regime','method'],key));row['cases']=len(values)
    row.update({name:statistics.mean(v[field] for v in values) for field,name in mapping.items()});rows.append(row)
with (out/'loss_decomposition.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
report={'plannerCalls':sum(float(x['plannerCalls']) for x in cpu),'deadlineMisses':sum(float(x['deadlineMisses']) for x in cpu),
 'maximumPlannerSeconds':max(float(x['plannerMaximumSeconds']) for x in cpu),
 'maximumReservedProbeFraction':max(float(x['reservedProbeBits'])/float(x['scheduledBits']) for x in cpu),
 'maximumActualProbeFraction':max(float(x['probeResourceFraction']) for x in cpu),
 'reportCalls':sum(float(x['reportCalls']) for x in cpu),
 'reportDeadlineMisses':sum(float(x['reportDeadlineMisses']) for x in cpu),
 'maximumReportSeconds':max(float(x['reportMaximumSeconds']) for x in cpu),
 'dispatchCalls':sum(float(x['dispatchCalls']) for x in cpu),
 'dispatchDeadlineMisses':sum(float(x['dispatchDeadlineMisses']) for x in cpu),
 'maximumDispatchSeconds':max(float(x['dispatchMaximumSeconds']) for x in cpu),
 'scope':'Mean per-case rates; exclusive HO/probe/CRC losses; route durations can differ'}
(out/'cost_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
