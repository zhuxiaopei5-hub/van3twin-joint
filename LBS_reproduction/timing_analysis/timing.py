"""Single-event geometry interventions. No changes to the serving sequence."""
from optimize import *
def scan(seed):
 raw=read(f'raw/s{seed}.csv');h=Link(np.fromfile(f'raw/s{seed}.bin','<f8').reshape(-1,9),vec(raw[0]['delays']))
 lines=[];scans=[]
 for k in [16,32]:
  a={r['arm']:r for r in raw if int(r['K'])==k}
  t,p=plan(a['P']);u,d=plan(a['D'])
  v0=h.score(t,p)
  vals=[]
  for j,b in enumerate(p):
   old=(0,)+p;src=old[j]
   def benefit(x):
    x=np.atleast_1d(x)
    return (h.at(x+40)[:,src]-h.at(x+40+h.dur[j])[:,b])/1e6/h.sec
   base=benefit(t[j])[0]
   xt=u[d.index(b)];xf=u[j]
   shifts=np.arange(-150,151)
   grid=t[j]+160*shifts
   assert min(grid)>=(t[j-1]+40+h.dur[j-1] if j else 0) and max(grid)+40+h.dur[j]<(t[j+1] if j+1<len(t) else h.end)
   x=benefit(grid)-base
   assert abs(x[150])<1e-8
   gains=benefit([xt,xf])-base
   for when,delta in zip([xt,xf],gains):
    assert abs(h.score(t[:j]+(when,)+t[j+1:],p)-v0-delta)<1e-6
   vals.append(gains)
   lines.append(dict(seed=seed,K=k,route=seed%1000//100,event=j+1,src=src+1,dst=b+1,last=int(j==len(t)-1),Ptime=t[j]/8000,Dexit=xt/8000,Dfirst=xf/8000,gainExit=gains[0],gainFirst=gains[1],early1=x[100],late1=x[200],early2=x[50],late2=x[250]))
   if j==len(t)-1:
    for z,gain in zip(shifts,x):scans.append(dict(seed=seed,K=k,route=seed%1000//100,shift_ms=z*20,gain=gain))
  for label,i in [('T',0),('Tfirst',1)]:
   assert abs(sum(g[i] for g in vals)+v0-h.score(*plan(a.get(label,a['T']))))<1e-6
 return lines,scans
if __name__=='__main__':
 lines=[];scans=[]
 for seed in sorted(int(p.stem[1:]) for p in Path('raw').glob('s*.csv')):
  a,b=scan(seed);lines+=a;scans+=b
 assert len(scans)==120*2*301
 save('output/event_delta.csv',lines)
 save('output/last_scan.csv',scans)
