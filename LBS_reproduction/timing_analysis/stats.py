from optimize import *
from collections import defaultdict
from statistics import mean
def num(x,f):return np.array([float(a[f]) for a in x])
def group(x,*keys):
 d=defaultdict(list)
 for a in x:d[tuple(int(a[k]) for k in keys)].append(a)
 return sorted(d.items())
def weights(rows,seed=171221):
 rng=np.random.default_rng(seed)
 groups=group(rows,'route')
 assert [v for _,g in groups for v in g]==rows
 return np.concatenate([rng.multinomial(len(g),np.ones(len(g))/len(g),size=5000) for _,g in groups],axis=1)/len(rows)
def snapshot(d):
 table=[];contrasts=[];contrib=[]
 for k in (16,32):
  for r in range(7):
   a=[x for x in d if int(x['K'])==k and (r==0 or int(x['route'])==r)]
   if not a:continue
   w=weights(a);get=lambda f:num(a,f)
   record=dict(K=k,route=r,n=len(a),conflicts=sum(get('blocked')))
   for f in ('P','D','T','S','Dtrack','Tfirst','Sfirst','next','geo_P','geo_D','opt_time','opt_target','joint','joint_end','joint_Dcap','joint_exact','opt_Dtime'):
    record[f]=get(f).mean()
   table.append(record)
   def add(label,x):
    lo,hi=np.percentile(w@x,[2.5,97.5]);contrasts.append(dict(K=k,route=r,n=len(x),contrast=label,delta=np.mean(x),lo=lo,hi=hi,better=int(sum(x>1e-6)),worse=int(sum(x< -1e-6))))
   for f in ('D','T','S','Dtrack','Tfirst','Sfirst','next'):
    add(f+'-P',get(f)-get('P'))
    add(f+'-D',get(f)-get('D'))
    add('geo_'+f+'-P',get('geo_'+f)-get('geo_P'))
    for j in ('crc','gap','out2','out3','BER'):add(f+'-P_'+j,get(f+'_'+j)-get('P_'+j))
   for f in ('opt_time','opt_target','joint','joint_end','joint_Dcap','joint_exact','opt_Dtime'):
    add(f+'-geoP',get(f)-get('geo_P'));add(f+'-geoD',get(f)-get('geo_D'))
   add('joint-opt_time',get('joint')-get('opt_time'))
   add('joint_Dcap-joint',get('joint_Dcap')-get('joint'))
   for tx,sx in [('T','S'),('Tfirst','Sfirst')]:
    add(tx+'-interaction',get('P')+get('Dtrack')-get(tx)-get(sx))
    add(tx+'-marginal',.5*(get(tx)-get('P')+get('Dtrack')-get(sx)))
    add(sx+'-marginal',.5*(get(sx)-get('P')+get('Dtrack')-get(tx)))
   if r==0:
    for f in ('T','S','Tfirst','Sfirst','Dtrack','next','P','D'):
     assert np.max(abs(get(f)+get(f+'_crc')+get(f+'_gap')-255.2544))<1e-6
 return table,contrasts
if __name__=='__main__':
 a=read('output/pairs.csv')
 assert len(a)==240
 table,contrasts=snapshot(a)
 save('output/summary.csv',table);save('output/deltas.csv',contrasts)
 for x in table:
  print(x['K'],x['route'],x['conflicts'],*[round(x[f]-x['P'],4) for f in ('D','T','S','Tfirst','Sfirst','next')],*[round(x[f]-x['geo_P'],4) for f in ('opt_time','opt_target','joint','joint_Dcap')])
 out=[]
 for (k,r,j),g in group(read('output/event_delta.csv'),'K','route','event'):
  out.append(dict(K=k,route=r,event=j,src=g[0]['src'],dst=g[0]['dst'],**{key:num(g,key).mean() for key in ('Ptime','Dexit','Dfirst','gainExit','gainFirst','early1','late1','early2','late2')}))
 save('output/events.csv',out)
 out=[]
 for (k,r,m),g in group(read('output/last_scan.csv'),'K','route','shift_ms'):
  assert len(g)==20
  out.append(dict(K=k,route=r,shift_ms=m,gain=num(g,'gain').mean()))
 save('output/sweep.csv',out)
