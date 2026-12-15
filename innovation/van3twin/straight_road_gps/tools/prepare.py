"""Derive road stations and verify GPS switching. Retain only relative times and no GPS coordinates."""
from pathlib import Path
import csv, json, math, hashlib, statistics, sys
root=Path(__file__).resolve().parents[1]
ref=root/'reference'
data=Path(sys.argv[1])/'monitor_exp'
files={}
def record(p):
    files[str(p.relative_to(data))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p
def read(p):
    with record(p).open() as f: return list(csv.DictReader(f))
sites=[(math.radians(float(r['lat'])),math.radians(float(r['lon']))) for r in read(data/'road_polyline_20260602_nodes.csv')]
assert len(sites)==5
s=[0.]
for (x,y),(u,v) in zip(sites,sites[1:]):
    s.append(s[-1]+6371000*math.hypot(x-u,(y-v)*math.cos(sites[0][0])))
print(s)
h=2
bounds=[(x+y)/2 for x,y in zip(s,s[1:])]
audit={}
for trial in ['2021','2023','2022']:
    run='trace_a2gps_road5_20260604_'+trial
    def path(label):return data/'results'/('pulled_'+run)/(run+'_'+label)
    gates=read(path('coord_gate_coord.csv'))
    prev=0
    changes=[]
    for r in gates:
        x=float(r['x_road_m'])
        actual=int(r['active_node_id'])
        if r['reason'] in ('no_position','stale_position','invalid_gps'):
            pred=0
        elif prev and [0,*bounds][prev-1]-h<=x<=[*bounds,s[-1]+.001][prev-1]+h:
            pred=prev
        else:
            pred=1+sum(x>b for b in bounds)
        assert actual==pred, (run,r,pred)
        if actual and actual!=prev: changes.append(x)
        prev=pred
    audit[trial]=dict(matched=len(gates),activation_m=changes)
    assert len(changes)==5
print(audit)
meta=json.loads(record(path('coord_meta.json')).read_text())
assert (meta['gate_period_ms'],meta['gate_timeout_ms'],meta['gps_stale_ms'])==(100,500,1500)
for k in range(1,6):
    m=json.loads(record(path('node%d_meta.json'%k)).read_text())
    assert (m['trace_mode'],m['frame_bytes'],int(m['rate_flag'],16))==('a2gps',2176,0x0011D407)
pos=read(path('vehicle1_pc5_tx.csv'))
t=[int(x['tx_mono_ns']) for x in pos]
assert abs(statistics.median(y-x for x,y in zip(t,t[1:]))/1e6-200)<1 and {p['payload_bytes'] for p in pos}=={'44'}
end_ns=max(int(v['fix_mono_ns']) for v in read(path('vehicle1_gps.csv')))
rows=read(path('vehicle1_wifi_rx.csv'))
with (ref/'wifi_real.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['rx_ns','wifi','seq','rssi1_dbm'])
    for row in rows:
        assert int(row['rate_flag'])==0x0011d407 and row['frame_bytes']=='2176'
        w.writerow([row[k] for k in ['rx_mono_ns','node_id','seq','rssi1']])
(ref/'audit.json').write_text(json.dumps(dict(source=run,sha256=files,road_m=s,inferred_boundaries_m=bounds,hysteresis_m=h,checks=audit,rx_count=len(rows),last_gps_ns=end_ns),indent=2))
(ref/'stations.txt').write_text(' '.join(map(str,s))+'\n')
