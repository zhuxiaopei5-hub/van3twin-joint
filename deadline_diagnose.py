"""Explain aggregate timing using v1.1 logs when available. No inference inputs."""
import csv, os, statistics as st
from pathlib import Path
from budget_run import sha
from budget_analyze import save

HERE=Path(__file__).resolve().parent
OUT=HERE/'deadline_results'

def read_csv(p):
    with open(p) as f:return list(csv.DictReader(f))

def decompose(d,x):
    assert sha(d/'packets.csv')==x['packet_sha256']
    controls={}
    for r in read_csv(d/'packets.csv'):
        if r['event']=='WIRE_TX' and r['target']!='0':
            controls.setdefault(int(r['seq']),r)
    chain=list(controls.values())
    start=float(chain[0]['time_s']);end=float(chain[-1]['time_s'])
    nominal=idle=repairs=0
    for a,b in zip(chain,chain[1:]):
        gap=float(b['time_s'])-float(a['time_s'])
        if a['kind']=='8':repairs+=gap
        else:
            cost=.012+int(a['bitmap'])/600*612*.000243734286969
            nominal+=cost;idle+=gap-cost
    last=float(x['last_tx_s']);tail=last-end
    assert abs(start+nominal+idle+repairs+tail-last)<1e-8
    return dict(run=x['run'],policy=x['policy'],first_ms=1000*start,nominal_ms=1000*nominal,
                extra_wait_ms=1000*idle,repair_ms=1000*repairs,after_last_ms=1000*tail,
                last_tx_ms=1000*last,repair_rounds=sum(c['kind']=='8' for c in chain),
                short4=sum(c['kind']=='5' and c['bitmap']=='2400' for c in chain),
                partial=int(x['partial']),decoding=int(x['decoding']))

def produce(root,rows,names,dest):
    records=[decompose(root/'brief/150/8'/x['run']/x['policy'],x) for x in rows if x['policy'] in names]
    save(OUT/dest,records)
    for k in names:
        subset=[r for r in records if r['policy']==k]
        print(k,*(round(st.mean(x[j] for x in subset),2) for j in list(records[0])[2:]))
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    if (HERE/'budget_raw/brief/150/8/21/JC8/packets.csv').exists():
        produce(HERE/'budget_raw',read_csv('budget_results/holdout/runs.csv'),('JC8','R8','D8'),'baseline_timing.csv')
    if (OUT/'confirm/runs.csv').exists():
        produce(Path(os.getenv('DEADLINE_ROOT',HERE/'deadline_raw')),read_csv(OUT/'confirm/runs.csv'),('JC8','R8','D8','T1','T7','D7new','R7new'),'confirm_timing.csv')
