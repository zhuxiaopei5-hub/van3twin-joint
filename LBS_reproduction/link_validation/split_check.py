from devgate import *
from geometry import load,intersect
import numpy as np
o=D/'output'
ss=[983000+100*r+j for r in range(1,7) for j in range(1,21)]
g=load('gnb');pc=load('pts');geo=[]
for r in range(1,7):
 z=np.loadtxt(D/f'split/positions{r}.csv',delimiter=',')
 truth=np.array([intersect(a,z[:,:2]) for a in g]).T
 cache=z[:,3:]>0
 err=np.linalg.norm(pc[z[:,2].astype(int)-1,:]-z[:,:2],axis=1)
 geo.append(dict(route=r,blocks=len(z),links=truth.size,cacheOnly=int((~truth&cache).sum()),positionOnly=int((truth&~cache).sum()),maxDisplacement=max(err),blocksWithError=int(np.any(truth!=cache,1).sum())))
print(geo);save(o/'position_audit.csv',geo)
ref={(int(x['seed']),int(x['K']),x['method']):x for x in rows(o/'runs.csv') if x['variant']=='coh_both'}
xs=read(D/'split');data={(int(x['seed']),int(x['K']),int(x['arm'])):x for x in xs}
assert len(data)==len(xs)==480
out=[]
for k in [16,32]:
 for r in range(7):
  sub=[s for s in ss if r==0 or s%1000//100==r]
  for s in sub:
   for j in (1,2):
    x=data[s,k,j];q=ref[s,k,['','PROB','DIST3D'][j]]
    assert abs(float(x['Mbps'])-float(q['Mbps']))<1e-6
    assert abs(sum(float(x[f]) for f in ('same','different','otherGap'))-float(q['crcMbps']))<1e-6
   assert abs(float(data[s,k,1]['diffTime'])-float(data[s,k,2]['diffTime']))<1e-8
  def gap(f):return mean(float(data[s,k,1][f])-float(data[s,k,2][f]) for s in sub)
  def avg(f):return mean(float(data[s,k,1][f]) for s in sub)
  out.append(dict(route=r,K=k,n=len(sub),new=gap('Mbps'),geometric=gap('geoMbps'),geoChange=gap('geoMbps')-gap('Mbps'),crcSaving=-gap('crc'),same=-gap('same'),different=-gap('different'),otherGap=-gap('otherGap'),differentSeconds=avg('diffTime')))
  if not r:print(out[-1])
save(o/'partition.csv',out);save(o/'partition_raw.csv',xs)
(D/'split.sha256').write_text(digest([D/'diagnostics/replay.m',D/'diagnostics/examples.m',D/'audit/examples.csv',D/'replay.sh',D/'split_check.py',*list((D/'split').glob('*.csv'))]))
e=rows(D/'audit/examples.csv')
for r in range(1,7):
 for k in [16,32]:
  s=983001+100*r
  window=[x for x in e if int(x['seed'])==s and int(x['K'])==k]
  for j,f in [(1,'probCRC'),(2,'distCRC')]:
   assert abs(sum(float(x[f]) for x in window)-float(data[s,k,j]['crc']))<1e-6
  assert abs(sum(float(x['end'])-float(x['start']) for x in window if x['probCell']!=x['distCell'] and '0' not in (x['probCell'],x['distCell']))-float(data[s,k,1]['diffTime']))<1e-6
