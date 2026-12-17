from devgate import *
import numpy as np
from collections import Counter
ks=[0,2,4,8,16,32]
fields={'rate':'handoverRate','intPct':'interruptionPercent','losPct':'outageLoSPercent','ber2Pct':'outageBER1e2Percent','ber3Pct':'outageBER1e3Percent','BER':'BER','Mbps':'throughputMbps'}
payload={'losPct':'payloadLoS','ber2Pct':'payload2','ber3Pct':'payload3'}
def main():
 preview='--preview' in sys.argv
 o=D/('tmp/preview' if preview else 'output');o.mkdir(exist_ok=True)
 subprocess.run(['sha256sum','--quiet','-c','verified.lock'],cwd=D,check=True)
 db={(int(x['seed']),int(x['K']),x['method'],x['variant']):x for x in read(D/'final')} if preview else get('final')
 N=20
 if preview:
  N=next((j-1 for j in range(1,21) if any((983000+100*r+j,16,'PROB','legacy') not in db for r in range(1,7))),20)
 assert N>0
 ss=[983000+100*r+j for r in range(1,7) for j in range(1,N+1)]
 if not preview:
  assert set(db)=={(s,k,m,v) for s,k in product(ss,ks) for m,v in variants}
  for p in [P/'output/runs.csv',L/'reports/main_profile_all_cases.csv']:
   assert not set(ss)&{int(x['seed']) for x in rows(p)}
  for p in ['dev','v1/dev','pilot']:assert not set(ss)&{int(x['seed']) for x in read(D/p)}
  for s,k,m in product(ss,ks,['DIST3D','PROB']):
   assert all(db[s,k,m,'coh_both'][f]==db[s,k,m,'coh_prior'][f] for f in ['events','path','intPct','pingpong','gapMbps','seconds'])
  save(o/'runs.csv',list(db.values()))
  (D/'raw.sha256').write_text(digest(list((D/'final').glob('*.csv'))))
 def series(m,k,f,n=1):
  t=sel(m,n) if n!=2 else (sel(m,1)[0],'coh_prior')
  return np.array([float(db[s,k,*t][f]) for s in ss])
 def target(m,k,f):return paper[m,k,fields[f]]
 def value(m,k,f,n=1,b=1):return series(m,k,payload.get(f,f) if b else f,n).mean()
 out=[];ma=[]
 for m,f in product(methods,fields):
  err=[]
  for k in ks:
   a=target(m,k,f);u=value(m,k,f,0,0);v=value(m,k,f)
   out.append(dict(method=m,K=k,metric=f,paper=a,legacy=u,new=v,old_error=u-a,new_error=v-a,n=len(ss)))
   err.append([abs(u-a),abs(v-a)])
  a,b=np.mean(err,0);ma.append(dict(method=m,metric=f,legacy=a,new=b,change=b-a))
 save(o/'comparison.csv',out);save(o/'mae.csv',ma)
 metrics={'LoS':['losPct'],'BER2':['ber2Pct'],'BER3':['ber3Pct'],'BER_both':['ber2Pct','ber3Pct'],'all':list(payload)}
 fac=[];diff=[]
 for n,b in product(range(2),range(2)):
  for m,f,k in product(methods,payload,ks):
   a=target(m,k,f);v=value(m,k,f,n,b)
   diff.append(dict(channel_bundle=n,bit_weight_and_LUT=b,method=m,K=k,metric=f,paper=a,local=v,error=v-a))
  for tag,fs in metrics.items():
   for group,kk in [('full',ks),('high',[16,32])]:
    ee=np.array([series(m,k,payload[f] if b else f,n)-target(m,k,f) for m,k,f in product(methods,kk,fs)])
    fac.append(dict(channel_bundle=n,bit_weight_and_LUT=b,metrics=tag,Kgroup=group,npoints=len(ee),mae=abs(ee.mean(1)).mean(),bias=ee.mean()))
 save(o/'fig8_grid.csv',fac);save(o/'fig8_points.csv',diff)
 # Resample trial IDs once within each route, jointly over K, arms and endpoints.
 rng=np.random.default_rng(20261216)
 w=np.concatenate([rng.multinomial(N,np.ones(N)/N,size=5000) for _ in range(6)],axis=1)/len(ss)
 def ci(x):return np.percentile(w@x,[2.5,97.5])
 gaps=[];pairs=[];route=[];paths=[];summ=[]
 for k in ks:
  def delta(f,n):return series('PROB',k,f,n)-series('DIST',k,f,n)
  def pd(f):return target('PROB',k,f)-target('DIST',k,f)
  a,v,b=[delta('Mbps',n) for n in (0,1,2)]
  g,c=-delta('gapMbps',1),-delta('crcMbps',1)
  assert np.max(abs(g+c-v))<1e-6
  l,h=ci(v);dl,dh=ci(v-a)
  gaps.append(dict(K=k,paper=pd('Mbps'),legacy=a.mean(),prior=b.mean(),new=v.mean(),lo=l,hi=h,change=(v-a).mean(),changeLo=dl,changeHi=dh,gapSaving=g.mean(),crcSaving=c.mean(),n=len(ss),nBetter=int(sum(v>1.e-8))))
  for f in fields:
   a0=delta(f,0);v0=delta(payload.get(f,f),1);lo,hi=ci(v0);l0,h0=ci(v0-a0)
   pairs.append(dict(K=k,metric=f,paper=pd(f),legacy=a0.mean(),new=v0.mean(),lo=lo,hi=hi,change=(v0-a0).mean(),changeLo=l0,changeHi=h0))
  for r in range(1,7):
   t=slice((r-1)*N,r*N)
   z=dict(route=r,K=k,n=N,legacy=a[t].mean(),prior=b[t].mean(),new=v[t].mean(),gapSaving=g[t].mean(),crcSaving=c[t].mean(),change=(v[t]-a[t]).mean())
   for m in methods[2:]:
    for f in ['events','gt16','lt10','avgBeamLoss','BER','Mbps','payloadLoS','payload2','payload3']:
     z[m+'_'+f]=series(m,k,f)[t].mean()
    for n in [0,1]:
     for path,count in Counter(db[s,k,*sel(m,n)]['path'] for s in ss[t]).items():
      paths.append(dict(route=r,K=k,method=m,bundle=n,path=path.rstrip('-'),count=count))
   route.append(z)
  for m,n in product(methods,range(2)):
   summ.append(dict(method=m,bundle=n,K=k,**{f:series(m,k,f,n).mean() for f in [*fields,*payload.values(),'events','pingpong','gapMbps','crcMbps','avgBeamLoss','gt16','lt10','initSeconds']}))
 save(o/'ranking.csv',gaps);save(o/'paired.csv',pairs);save(o/'routes.csv',route);save(o/'station_paths.csv',paths);save(o/'summary.csv',summ)
 print('N',N,'max array error',max(float(x['channelErr']) for x in db.values()))
 for x in gaps:print(*[round(y,5) for y in x.values()])
 for x in fac:
  if x['metrics'] in ['BER_both','all'] and x['Kgroup']=='full':print(*x.values())
if __name__=='__main__':main()
