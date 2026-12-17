"""Paired analysis, with route-stratified resampling of seeds. No tuning on final trials."""
from gate import D,L,read,write,paper
from itertools import product
from statistics import mean
from pathlib import Path
import math,subprocess,json,hashlib,sys
import numpy as np

arms={'A3_1dB':('A3_1dB','filtered_1dB'),'A3_3dB':('A3_3dB','filtered_3dB'),'DIST':('DIST','DIST'),'PROB':('original','mapped')}
methods=sorted(set(m for v in arms.values() for m in v))
ks=[0,2,4,8,16,32]
fields={'rate':'handoverRate','intPct':'interruptionPercent','losPct':'outageLoSPercent','ber2Pct':'outageBER1e2Percent','ber3Pct':'outageBER1e3Percent','BER':'BER','Mbps':'throughputMbps'}
extra=['nHO','pingpong','meanMs']
def key(x):return (int(x['route']),int(x['seed']),x['method'],int(x['K']))
def collect(preview=False):
    subprocess.run(['sha256sum','--quiet','-c','verified.lock'],check=True,cwd=D)
    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],check=True,cwd=L.parent)
    assert (D/'paper/paper_targets.csv').read_bytes()==(L/'assets/paper_reference/paper_targets.csv').read_bytes()
    # The archived numeric reference is sufficient for the offline comparison.
    frozen=L/'assets/paper_reference'
    for f in ('paper_targets.csv','provenance.json'):
        assert (D/'paper'/f).read_bytes()==(frozen/f).read_bytes()
    import os
    if os.environ.get('LBS_PAPER_DIR'):
        for entry in json.loads((D/'paper/provenance.json').read_text())['sources']:
            src=Path(os.environ['LBS_PAPER_DIR'])/entry['file']
            assert hashlib.sha256(src.read_bytes()).hexdigest()==entry['sha256']
    raw=[]
    for f in sorted((D/'final').glob('s*.csv')):
        z=read(f)
        assert len(z)==42 and {int(x['seed']) for x in z}=={int(f.stem[1:])}
        raw+=z
    db={key(x):x for x in raw}
    assert len(db)==len(raw)
    trials=range(1,7)
    n=min(sum(1 for r,s,b,k in db if r==i and k==16 and b=='mapped') for i in trials) if preview else 20
    if preview:
        n=min(max([j for j in range(n+1) if all((i,961000+100*i+q,'mapped',16) in db for q in range(1,j+1))]) for i in trials)
    assert n>0
    keys=[(i,961000+100*i+j) for i in trials for j in range(1,n+1)]
    expected={(i,s,b,k) for (i,s),(b,k) in product(keys,product(methods,ks))}
    if not preview:assert expected==set(db) and not list((D/'final').glob('*.part'))
    assert not ({int(x['seed']) for x in read(L.parent/'reports/main_profile_all_cases.csv')} & {s for _,s in keys})
    for i,s,b,k in expected:
        z=db[i,s,b,k]
        t=float(z['seconds']); h=int(z['nHO']); u=int(z['triggered'])
        assert 0<=u-h<=1 and abs(h/t-float(z['rate']))<1e-9
        assert len(z['path'].strip('-').split('-'))==h+1
        assert all(math.isfinite(float(z[a])) for a in fields)
        assert 0<=float(z['ber2Pct'])<=float(z['ber3Pct'])<=100
        assert 0<=float(z['losPct'])<=100 and 0<=float(z['BER'])<=1
        assert abs(sum(float(z[a]) for a in ['delivered','crcLost','gapLost'])-float(z['planned']))<.01
        assert abs(float(z['delivered'])/t/1e6-float(z['Mbps']))<1e-6
        assert abs(float(z['planned'])/t/1e6-255.2544)<1e-6
        assert z['seconds']==db[i,s,'DIST',16]['seconds']
        assert (h==0)==math.isnan(float(z['meanMs']))
        if u==h and h>0:assert abs(h*float(z['meanMs'])/t/10-float(z['intPct']))<1e-7
    out=D/('tmp/preview' if preview else 'output')
    out.mkdir(exist_ok=True,parents=True)
    write(out/'runs.csv',[db[k] for k in sorted(expected)])
    rng=np.random.default_rng(45731)
    # Per-route resampling preserves pairing of cases in all six K values.
    sample=rng.integers(n,size=(2000,6,n))+np.arange(6)[None,:,None]*n
    def vector(b,k,f):return np.array([float(db[i,s,b,k][f]) for i,s in keys])
    def ci(v):
        return np.quantile(v[sample].mean(axis=(1,2)),[.025,.975])
    pts=[];routes=[];errors=[];summ=[]
    for a,(old,new) in arms.items():
        for k in ks:
            for b in sorted({old,new}):
                v={f:vector(b,k,f) for f in [*fields,*extra]}
                duration=(v['nHO']*np.nan_to_num(v['meanMs'])).sum()/max(1,v['nHO'].sum())
                summ.append(dict(method=b,K=k,n=len(keys),**{f:w.mean() for f,w in v.items() if f!='meanMs'},eventWeightedMs=duration,noHO=sum(v['nHO']==0),threeHO=sum(v['nHO']==3),pingpongCases=sum(v['pingpong']>0)))
                if k==16:
                    for i in trials:
                        ix=slice((i-1)*n,i*n)
                        routes.append(dict(route=i,method=b,n=n,**{f:w[ix].mean() for f,w in v.items() if f!='meanMs'},threeHO=sum(v['nHO'][ix]==3),noHO=sum(v['nHO'][ix]==0)))
            for f,t in fields.items():
                u=vector(old,k,f);v=vector(new,k,f);p=paper[a,k,t]
                delta=v-u;lo,hi=ci(delta)
                pts.append(dict(method=a,K=k,metric=f,n=len(keys),paper=p,old=u.mean(),new=v.mean(),signedError=v.mean()-p,absoluteErrorChange=abs(v.mean()-p)-abs(u.mean()-p),pairedDelta=delta.mean(),deltaLow=lo,deltaHigh=hi,source='Table III' if f=='BER' else 'digitized'))
        for f in fields:
            z=[x for x in pts if x['method']==a and x['metric']==f]
            e1,e2=[mean(abs(x[p]-x['paper']) for x in z) for p in ('old','new')]
            errors.append(dict(method=a,metric=f,maeOld=e1,maeNew=e2,closer=sum(x['absoluteErrorChange']<0 for x in z),farther=sum(x['absoluteErrorChange']>0 for x in z)))
    for name,z in [('comparison',pts),('route16',routes),('mae',errors),('means',summ)]:write(out/(name+'.csv'),z)
    assert len(pts)==168
    print('n per route',n,'rows',len(expected),'comparisons',len(pts))
    for b in ['A3_1dB','filtered_1dB','A3_3dB','filtered_3dB','original','mapped','DIST']:
        val=lambda f:vector(b,16,f).mean()
        print(b, '[K=0] HO/s, interruption%',round(vector(b,0,'rate').mean(),4),round(vector(b,0,'intPct').mean(),4),'[K=16] BER,Mbps,HO/s,PP',*[round(val(f),7) for f in ('BER','Mbps','rate','pingpong')])
    return out
if __name__=='__main__':collect('--preview' in sys.argv)
