"""Audit every gate, injected probe, air transmission, gain lookup, and successful reception."""
import csv,json,sys,math,bisect,hashlib
from collections import Counter,defaultdict
from pathlib import Path
root=Path(__file__).resolve().parents[1]
run=root/(sys.argv[1] if len(sys.argv)>1 else 'run1')
def rows(p):
    with p.open() as f:yield from csv.DictReader(f)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
meta=json.loads((run/'run.json').read_text())
assert meta['returncode']==0 and sha(root/'reference/stations.txt')==meta['stations']
for k,h in meta['source'].items():assert sha(root/'src'/k)==h
for k in ['channels','mobility']:assert sha(root/'inputs'/(k+'.csv'))==meta['input'][k+'_sha256']
poses={int(float(r['time_s'])*10):float(r['x']) for r in rows(root/'inputs/mobility.csv') if r['node']=='0' and r['active']=='1'}
assert len(poses)==230
for r in rows(run/'vehicle.csv'):
    if r['active']=='1':assert abs(poses[int(r['t_ns'])//100000000]-float(r['x_m']))<1e-6
stations=list(map(float,(root/'reference/stations.txt').read_text().split()))
limits=[(a+b)/2+2 for a,b in zip(stations,stations[1:])]
pc={};active=None;switches=[];gate={};wire=defaultdict(list);counts=Counter()
for r in rows(run/'control.csv'):
    t,s,n,d,x,v,sent=[int(r[k]) for k in ('t_ns','seq','wifi','selected','road_mm','valid_or_pos_seq','sent_ns')]
    event=r['event'];counts[event]+=1
    if event=='POS_TX':
        u=max(0,min(4,poses[t//100000000]/15))
        i=min(3,int(u));ref=stations[i]+(u-i)*(stations[i+1]-stations[i])
        assert abs(ref-x/1000)<=.000501 and t==sent and t==(s+1)*200000000
        pc[s]=(x,v,t)
    if event=='POS_RX':
        assert pc[s]==(x,v,sent) and sent<t
        last=(s,x,v,t)
    if event=='GATE':
        assert t==(s+1)*100000000
        if counts['POS_RX'] and last[2] and t-last[3]<=1500000000:
            assert (v,x)==last[:2] and d==1+bisect.bisect_left(limits,x/1000)
        else:assert d==0
        if d!=active:
            if d:switches.append([t/1e9,d,x/1000])
            active=d
        gate[s]=(t,d)
    if event=='WIRE_RX':
        assert gate[s]==(sent,d) and t>sent
        wire[n].append((t,s,d))
assert [k[1] for k in switches]==list(range(1,6))
assert all(len(wire[k])==len(gate) for k in range(1,6))
submitted={};air={};app={}
for r in rows(run/'probes.csv'):
    t,n,s=map(int,(r['t_ns'],r['wifi'],r['seq']))
    k=(n,s);e=r['event']
    if e=='SUBMIT':
        j=bisect.bisect_right(wire[n],(t,math.inf))-1
        start,gid,dst=wire[n][j]
        assert k not in submitted and j>=0 and gid==int(r['gate_seq']) and dst==n and 0<=t-start<=500000000
        submitted[k]=t
    elif e=='PHY_TX':
        assert k not in air and submitted[k]<=t
        air[k]=t
    elif e=='APP_RX':
        assert k not in app and air[k]<t
        app[k]=t
assert submitted.keys()==air.keys()
gains={(int(r['tx'])-1,round(float(r['time_s'])*10)):float(r['gain_db']) for r in rows(root/'inputs/channels.csv') if r['radio']=='0' and r['rx']=='0' and int(r['paths'])>0}
assert len(gains)==1150
powers={}
for r in rows(run/'channel-applied.csv'):
    if r['radio']!='0' or r['rx']!='0':continue
    tick=round(float(r['time_s'])*1e9);n=int(r['tx'])-1
    q=tick//100000000
    assert float(r['sample_time_s'])==q/10 and float(r['extra_loss_db'])==0
    p=float(r['model_rx_result_dbm'])
    assert abs(p-(20+gains[n,q]))<1e-6 and (n,tick) not in powers
    powers[n,tick]=p
assert powers.keys()=={(k[0],t) for k,t in air.items()}
rx={};err=0
for r in rows(run/'vehicle_rx.csv'):
    k=(int(r['wifi']),int(r['seq']))
    assert k not in rx and app[k]==int(r['rx_ns'])
    rx[k]=float(r['signal_dbm'])
    err=max(err,abs(rx[k]-powers[k[0],air[k]]))
assert rx.keys()==app.keys() and err<1e-6
result=dict(control=counts,activations_s_id_m=switches,submitted=len(submitted),phy_tx=len(air),delivered=len(rx),missed=len(air)-len(rx),max_power_error_db=err,by_wifi=[dict(id=n,tx=sum(k[0]==n for k in air),rx=sum(k[0]==n for k in rx)) for n in range(1,6)],logs={p.name:sha(p) for p in run.glob('*.csv')})
(run/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
