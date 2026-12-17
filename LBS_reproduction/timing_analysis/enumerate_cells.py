"""Independent enumeration at the unchanged trigger times, no DP or path pruning."""
from optimize import *
records={(int(a['seed']),int(a['K'])):a for a in read('output/pairs.csv')}
out=[]
for s,k in records:
 x=records[s,k]; raw=read(f'raw/s{s}.csv')
 r=next(u for u in raw if int(u['K'])==k and u['arm']=='P')
 t,p=plan(r);snr=np.fromfile(f'raw/s{s}.bin','<f8').reshape(-1,9)
 H=Link(snr,vec(r['delays']))
 cmd=np.array(t)+40
 cover=H.at(np.r_[cmd,H.end])-H.at(np.r_[0,cmd+H.dur[:len(t)]])
 choices=np.array([(0,)+b for b in itertools.product(range(9),repeat=len(t)) if all(g!=a for g,a in zip((0,)+b,b))])
 rates=cover[np.arange(len(p)+1),choices].sum(axis=1)/H.sec/1e6
 assert len(rates)==8**len(p) and abs(max(rates)-float(x['opt_target']))<1e-6
 out.append(dict(seed=s,K=k,route=x['route'],choices=len(choices),ties=sum(abs(rates-max(rates))<1e-6),gain=max(rates)-float(x['geo_P'])))
save('output/enumeration.csv',out)
print('sequences evaluated',sum(x['choices'] for x in out),'nonunique',sum(x['ties']>1 for x in out),'max change',max(x['gain'] for x in out))
