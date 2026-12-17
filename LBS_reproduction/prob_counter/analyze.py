"""All-seed, stratified paired analysis. Never average incomplete trials into an official result."""
from recheck import *
import json
import numpy as np
from collections import Counter
ks=[0,2,4,8,16,32]
arms=['A3_1dB','A3_3dB','DIST']+modes
fields={'rate':'handoverRate','intPct':'interruptionPercent','losPct':'outageLoSPercent','ber2Pct':'outageBER1e2Percent','ber3Pct':'outageBER1e3Percent','BER':'BER','Mbps':'throughputMbps'}
def analyze(preview):
    for wd,fn in [(D,'verified.lock'),(L.parent,'SHA256SUMS'),(A,'verified.lock'),(A,'raw.sha256')]:
        subprocess.run(['sha256sum','--quiet','-c',fn],cwd=wd,check=True)
    assert (D/'paper/paper_targets.csv').read_bytes()==(A/'paper/paper_targets.csv').read_bytes()
    # The archived numeric reference is sufficient for the offline comparison.
    frozen=L/'assets/paper_reference'
    for f in ('paper_targets.csv','provenance.json'):
        assert (D/'paper'/f).read_bytes()==(frozen/f).read_bytes()
    import os
    if os.environ.get('LBS_PAPER_DIR'):
        for entry in json.loads((D/'paper/provenance.json').read_text())['sources']:
            src=Path(os.environ['LBS_PAPER_DIR'])/entry['file']
            assert hashlib.sha256(src.read_bytes()).hexdigest()==entry['sha256']
    ds=get('final')
    routes=range(1,7)
    n=20
    if preview:
        while n and not all((972000+100*r+j,16,'algorithm2') in ds for r in routes for j in range(1,n+1)):n-=1
    assert n>0
    folder=D/('tmp/preview' if preview else 'output');folder.mkdir(parents=True,exist_ok=True)
    ss=[972000+100*r+j for r in routes for j in range(1,n+1)]
    keys=set(product(ss,ks,arms))
    if not preview:assert keys==set(ds) and not list((D/'final').glob('*.part'))
    for s in ss:
        assert len({ds[s,k,m]['seconds'] for k,m in product(ks,arms)})==1
        for k,m in product(ks,arms):
            x=ds[s,k,m]
            assert int(x['route'])==(s-972000)//100
            assert float(x['crcLost'])>=-.01 and float(x['gapLost'])>=-.01
            if int(x['triggered'])==int(x['nHO']) and int(x['nHO']):
                assert abs(int(x['nHO'])*float(x['meanMs'])/float(x['seconds'])/10-float(x['intPct']))<1e-7
        for f in ['path','nHO','BER','Mbps','intPct','pingpong']:
            assert len({ds[s,0,m][f] for m in modes})==1
    for other in [A/'output/runs.csv',L.parent/'reports/main_profile_all_cases.csv',*list((D/'dev').glob('s[0-9]*.csv'))]:
        assert not {int(z['seed']) for z in read(other)} & set(ss)
    write(folder/'runs.csv',[ds[t] for t in sorted(keys)])
    gen=np.random.default_rng(417251)
    boot=gen.integers(n,size=(5000,6,n))+np.arange(6)[None,:,None]*n
    def vec(m,k,f):return np.array([float(ds[s,k,m][f]) for s in ss])
    def interval(x):return np.quantile(x[boot].mean(axis=(1,2)),[.025,.975])
    sums=[];rt=[];pt=[];contrast=[];paths=[];mae=[]
    for k in ks:
        for m in arms:
            paper_method='PROB' if m in modes else m
            row=dict(method=m,K=k,**summary(ds,ss,k,m))
            for f,target in fields.items():
                v=vec(m,k,f);p=paper[paper_method,k,target];row[f]=v.mean()
                pt.append(dict(method=m,K=k,metric=f,paperMethod=paper_method,n=len(ss),paper=p,local=v.mean(),error=v.mean()-p,absError=abs(v.mean()-p),source='Table III' if f=='BER' else 'digitized'))
            count=vec(m,k,'nHO')
            row.update(events=int(count.sum()),nHO=count.mean(),noHO=sum(count==0),eventWeightedMs=(count*np.nan_to_num(vec(m,k,'meanMs'))).sum()/max(count.sum(),1))
            sums.append(row)
            for r in routes:
                z=[s for s in ss if (s-972000)//100==r]
                rt.append(dict(route=r,method=m,K=k,**summary(ds,z,k,m)))
                if m in modes:
                    for path,freq in Counter(ds[s,k,m]['path'] for s in z).most_common():
                        paths.append(dict(route=r,method=m,K=k,path=path,n=freq,reference=ref[r]))
        for u,v in [('algorithm2','consecutive'),('valid_sum','consecutive'),('algorithm2','valid_sum'),('algorithm2','DIST'),('consecutive','DIST'),('valid_sum','DIST')]:
            for f in [*fields,'nHO','pingpong','match','missing','wrong','extra']:
                delta=vec(u,k,f)-vec(v,k,f)
                lo,hi=interval(delta)
                contrast.append(dict(method=u,baseline=v,K=k,metric=f,n=len(ss),pairedDelta=delta.mean(),low=lo,high=hi,positive=sum(delta>1e-12),negative=sum(delta< -1e-12),ties=sum(abs(delta)<=1e-12)))
    for m,f in product(arms,fields):
        vals=[x['absError'] for x in pt if x['method']==m and x['metric']==f]
        mae.append(dict(method=m,metric=f,allK=mean(vals),highK=mean(vals[-2:]),lowK=mean(vals[:4])))
    assert len(pt)==252 and len({(x['paperMethod'],x['K'],x['metric']) for x in pt})==168
    for name,data in [('comparison',pt),('routes',rt),('summary',sums),('contrasts',contrast),('paths',paths),('mae',mae)]:
        write(folder/(name+'.csv'),data)
    print(folder,len(keys),'runs',n,'per route')
    for a in sums:
        if a['K']>=16:print(a['K'],a['method'],*[round(a[f],7) for f in ['match','missing','wrong','extra','pingpong','BER','Mbps']])
    for b in contrast:
        if b['K']>=16 and b['method']=='algorithm2' and b['metric']=='Mbps':print(b['K'],b['baseline'],*[round(b[f],5) for f in ['pairedDelta','low','high']])
if __name__=='__main__':analyze('--preview' in sys.argv)
