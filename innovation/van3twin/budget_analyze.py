"""Audit the live budget gate and compare on matched simulation RNG run numbers."""
import csv,json,math,sys,statistics as st
from collections import Counter,defaultdict
from pathlib import Path
from budget_run import HERE, ROOT, directory, jobs, POLICIES, PARITY, HOLDOUT, PACE, validate, sha, EXE

N=65536
DURATION=22.50-3.16

def measure(loss,seed,mb,k):
    d=directory(loss,seed,k,mb)
    meta=json.loads((d/'manifest.json').read_text())
    assert meta['packets']==sha(d/'packets.csv')
    used=validate(d,loss,seed,k,mb,True)
    c=Counter(json.loads((d/'run-summary.json').read_text())['counts'])
    b=next(csv.DictReader((d/'budget.csv').open()))
    unique=int((d/'deadline.txt').read_text())
    recv={};decoded=0;seen=set();started=set();taken=[];issued=0;done=False
    per_event=Counter()
    with open(d/'packets.csv') as file:
        for x in csv.DictReader(file):
            ev=x['event'];per_event[ev]+=1
            t=float(x['time_s'])
            if ev=='PC5_RX' and x['kind']=='3':
                recv[x['seq']]=(t,int(x['target'])&7)
            elif ev=='WIRE_TX' and int(x['target']):
                stamp,target=recv[x['seq']]
                assert stamp<=t and target==int(x['dst'])==int(x['target'])
                if x['kind']=='5':
                    assert int(x['chunk'])==issued
                    issued+=int(x['bitmap'])
                else:assert x['kind']=='8'
                if not taken or taken[-1]!=target:taken.append(target)
            elif ev=='DECODE_START' and t<=22.50:
                base=int(x['chunk'])
                assert base not in started
                started.add(base)
            elif ev=='DECODE_DONE' and t<=22.50:
                base=int(x['chunk'])
                assert 0<=base<N and base%600==0 and base not in seen
                seen.add(base)
                decoded+=min(600,N-base)
            elif ev=='OBJECT_COMPLETE' and t<=22.50:done=True
    for ev in ['PC5_TX','WIRE_TX','POLL_TX','HANDOVER','PROBE_TX','DECODE_DONE']:
        assert per_event[ev]==c[ev]
    assert c['HANDOVER']==max(0,len(taken)-1)
    assert seen<=started
    decoding=sum(min(600,N-base) for base in started-seen)
    assert decoded+decoding<=unique<=issued==int(b['issued_frames']) and done==(decoded==N)
    assert c['PROBE_TX']==10+c['POLL_TX']
    assert float(b['last_tx_s'])<22.5
    return dict(loss_db=loss,cap_mb=mb,run=seed,policy=k,
        decoded=decoded,decoded_pct=100*decoded/N,goodput_mbps=decoded*2176*8/DURATION/1e6,
        unique=unique,decoding=decoding,partial=unique-decoded-decoding,complete=int(done),data_bytes=used,cap_hit=int(used+2208>mb*10**6),
        efficiency_pct=decoded*217600/used,source_tx=c['WIFI_TX'],parity_tx=c['PARITY_TX'],
        tail_tx=c['TAIL_TX'],topup=c['extra_parity_tx'],repair_tx=c['repair_tx'],
        overhead_pct=100*(c['PARITY_TX']+c['TAIL_TX']+c['repair_tx']-c['extra_parity_tx'])*2208/used,
        switch=c['HANDOVER'],probes=c['PROBE_TX'],wire=c['WIRE_TX'],poll=c['POLL_TX'],pc5=c['PC5_TX'],
        ctrl_bytes=48*c['PROBE_TX']+32*(c['POLL_TX']+c['WIRE_TX']+c['PC5_TX']),
        last_tx_s=float(b['last_tx_s']),packet_sha256=meta['packets'],binary=meta['binary'])

def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)

def aggregate(rows,out,methods=POLICIES):
    assert all(len({a['binary'] for a in rows if a['policy']==k})==1 for k in methods)
    out.mkdir(exist_ok=True,parents=True)
    save(out/'runs.csv',rows)
    group=defaultdict(list);cells=defaultdict(dict)
    for a in rows:
        l,m,i,k=(a[key] for key in ('loss_db','cap_mb','run','policy'))
        assert k not in cells[l,m,i]
        group[l,m,k].append(a);cells[l,m,i][k]=a
    summary=[]
    for (l,m,k),sub in sorted(group.items()):
        cols=list(sub[0])[4:-2]
        z=dict(loss_db=l,cap_mb=m,policy=k,n=len(sub),completed=sum(r['complete'] for r in sub),hits=sum(r['cap_hit'] for r in sub))
        z.update({x:st.mean(r[x] for r in sub) for x in cols})
        summary.append(z)
    save(out/'summary.csv',summary)
    raw=[];pairs=[];cols=['decoded_pct','goodput_mbps','efficiency_pct','data_bytes','ctrl_bytes','switch','probes','overhead_pct','topup','complete']
    for (l,m,i),g in sorted(cells.items()):
        assert set(g)==set(methods)
        for k in methods[:-1]:
            row=dict(loss_db=l,cap_mb=m,run=i,control=k,equal_usage=int(g[k]['data_bytes']==g[methods[-1]]['data_bytes']))
            row.update({x:g[methods[-1]][x]-g[k][x] for x in cols});raw.append(row)
    save(out/'deltas.csv',raw)
    for l,m in sorted({(l,m) for l,m,i in cells}):
        for k in methods[:-1]:
            sub=[r for r in raw if (r['loss_db'],r['cap_mb'],r['control'])==(l,m,k)]
            vals=[r['decoded_pct'] for r in sub];n=len(vals)
            z=dict(loss_db=l,cap_mb=m,control=k,n=n,equal_usage=sum(r['equal_usage'] for r in sub),
                wins=sum(x>0 for x in vals),ties=vals.count(0),losses=sum(x<0 for x in vals))
            z.update({x:st.mean(r[x] for r in sub) for x in cols})
            z.update(min_pp=min(vals),max_pp=max(vals))
            if n in (5,30):
                hw={5:2.776445105,30:2.045229642}[n]*st.stdev(vals)/math.sqrt(n)
                z.update(low95=st.mean(vals)-hw,high95=st.mean(vals)+hw)
            pairs.append(z)
    save(out/'pairs.csv',pairs)
    print(out,len(rows),'runs,',len(cells),'matched sets,',len(raw),'paired deltas')
if __name__=='__main__':
    assert __debug__
    stages=sys.argv[1:] or ['pilot','plus']
    plan=[task for stage in stages for task in jobs(stage)]
    out=HERE/'budget_results'/('_'.join(stages))
    aggregate([measure(*x) for x in plan],out,PARITY if stages==['parity'] else HOLDOUT if stages==['holdout'] else PACE if stages==['pacing'] else POLICIES)
