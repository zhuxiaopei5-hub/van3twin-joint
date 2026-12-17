from pathlib import Path
import os,csv,json,math
import numpy as np
D=Path(__file__).resolve().parent
L=D.parent/'lbs_handover'
A=D/'audit'
m=json.loads((L/'data/baoan_map2d.json').read_text())
def load(f):return np.loadtxt(A/(f+'.csv'),delimiter=',')
def write(path,rows):
 with open(path,'w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def intersect(st,points):
 # segment / vertical prism entry from each footprint edge; UE outside or endpoint inside
 x,y,z=st; dx=points[:,0]-x;dy=points[:,1]-y; blocked=np.zeros(len(dx),bool)
 for b in m['buildings']:
  poly=list(zip(b['x'],b['y']))
  for (a,c),(e,g) in zip(poly,poly[1:]+poly[:1]):
   ex=e-a;ey=g-c;det=dx*ey-dy*ex
   with np.errstate(divide='ignore',invalid='ignore'):
    t=((a-x)*ey-(c-y)*ex)/det;u=((a-x)*dy-(c-y)*dx)/det
   blocked|=(t>1e-8)&(t<1-1e-8)&(u>=0)&(u<=1)&(z+t*(1.5-z)<=b['h'])
 return ~blocked
def run():
 pts=load('pts');gnb=load('gnb');rays=load('rays')
 truth=np.array([intersect(g,pts) for g in gnb])
 cache=rays[:,2].reshape(9,-1).astype(bool)
 rows=[]
 for j in range(9):
  rows.append(dict(cell=j+1,total=len(pts),bothLos=sum(truth[j]&cache[j]),bothBlocked=sum(~truth[j]&~cache[j]),onlyCacheLos=sum(~truth[j]&cache[j]),onlyPrismLos=sum(truth[j]&~cache[j])))
 write(A/'geometry.csv',rows)
 print('footprints',len(m['buildings']),'pairs',truth.size,'disagree',np.sum(cache!=truth))
 los=rays[rays[:,2]==1];delta=los[:,11]-los[:,7];err=np.degrees(np.abs(np.angle(np.exp(1j*(los[:,12]-los[:,5]))))+np.abs(los[:,13]-los[:,6]))
 print('ray1 LoS FS loss max error',abs(delta).max(),'max sum dir error',max(err))
 assert abs(delta).max()<0.05 and max(err)<.5
 paper={(x['algorithm'],x['K'],x['metric']):float(x['value']) for x in csv.DictReader(open(D/'paper/paper_targets.csv'))}
 bounds=[]
 for (a,k,f),b in paper.items():
  if f!='BER':continue
  p=paper[a,k,'outageBER1e2Percent']/100;q=paper[a,k,'outageBER1e3Percent']/100
  assert p<=q
  limit=.009*p+.001*q
  bounds.append(dict(method=a,K=k,tableBER=b,lowerBound=limit,excess=limit-b,incompatible=int(limit>b)))
 write(A/'bounds.csv',bounds);print('pairing inconsistent',sum(x['incompatible'] for x in bounds))
 out=[]
 for name in ['legacy','phy1','phy3','phy4']:
  a=load(name)
  for col in (1,3):
   for t in (.01,.001):
    ix=np.flatnonzero(a[:,col]<=t)
    if len(ix):
     i=ix[0];snr=float(np.interp(t,a[i-1:i+1,col][::-1],a[i-1:i+1,0][::-1]))
    else:snr='outside'
    out.append(dict(table=name,metric=['','decoded','','raw'][col],limit=t,snr_dB=snr))
 write(A/'crossings.csv',out)
if __name__=='__main__':run()
