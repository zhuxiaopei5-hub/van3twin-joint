"""Verify diagnostic statements independently against the locked runs and raw traces."""
from pathlib import Path
import csv
import numpy as np
D=Path(__file__).resolve().parent.parent
def read(f):
    with (D/f).open() as r:return list(csv.DictReader(r))
rows=read('output/runs.csv')
for key,used,hi in [('A3_1dB',109,252),('A3_3dB',100,187),('filtered_1dB',0,28),('filtered_3dB',0,12),('DIST',0,4),('original',0,10),('mapped',0,3)]:
    v=[int(x['triggered']) for x in rows if x['method']==key]
    assert (len(v),sum(a>64 for a in v),max(v))==(720,used,hi)
mapped={(int(x['seed']),int(x['K'])):x for x in rows if x['method']=='mapped'}
for r,k,path,count in [(2,16,'1-3-4-',12),(2,32,'1-',5),(6,32,'1-6-9-',13),(6,16,'1-3-6-9-',18)]:
    assert sum(x['path']==path for (s,j),x in mapped.items() if int(x['route'])==r and j==k)==count
assert mapped[961601,16]['path']=='1-3-6-9-' and mapped[961601,32]['path']=='1-6-9-'
probes=read('diagnosis/maxcounts.csv')
assert len(probes)==5
for z in probes:
    s,k=int(z['seed']),int(z['K'])
    x=mapped[s,k]
    assert abs(float(x['Mbps'])-float(z['Mbps']))<1e-6 and abs(float(x['BER'])-float(z['BER']))<1e-9
    a=np.loadtxt(D/f'diagnosis/trace_{s}_{k}.csv',delimiter=',')
    t,u,c=a.T[:3]
    act=(t>=float(z['from_s'])) & (t<float(z['to_s']))
    falling=act[1:] & (u[1:]==1) & (np.diff(c)<0) & (c[:-1]<k)
    label=np.argmax(a[:,3:],axis=1)
    assert c[act].max()==int(z['maxCount']) and (c<=k).all()
    assert falling.sum()==int(z['nResets']) and (falling & (np.diff(label)!=0)).sum()==int(z['modelChangesAtReset'])
print('Diagnostic paths, counters and sampling coverage verified.')
