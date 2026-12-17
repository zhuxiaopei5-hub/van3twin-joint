import hashlib,csv,sys
from pathlib import Path
from statistics import mean
from itertools import product
D=Path(__file__).resolve().parent
L=D.parent/'lbs_handover'
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def write(p,data):
    with p.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
paper={(x['algorithm'],int(x['K']),x['metric']):float(x['value']) for x in read(L/'assets/paper_reference/paper_targets.csv')}
import subprocess,math
A=D.parent/'alignment'
ref={1:'1-2-',2:'1-3-4-',3:'1-3-5-',4:'1-3-6-7-',5:'1-3-6-8-',6:'1-3-6-9-'}
modes=['consecutive','algorithm2','valid_sum']
def get(stage):
    ds={}
    for p in sorted((D/stage).glob('s[0-9]*.csv')):
        for x in read(p):
            r=int(x['route']);s=int(x['seed']);k=int(x['K']);m=x['method']
            assert p.stem==f's{s}' and (s,k,m) not in ds
            n=int(x['nHO']);t=float(x['seconds'])
            assert len(x['path'].strip('-').split('-'))==1+n and abs(n/t-float(x['rate']))<1e-9
            assert 0<=int(x['triggered'])-n<=1 and 0<=float(x['intPct'])<=100
            assert abs(sum(float(x[a]) for a in ['delivered','crcLost','gapLost'])-float(x['planned']))<.01
            assert abs(float(x['planned'])/t/1e6-255.2544)<1e-6 and abs(float(x['delivered'])/t/1e6-float(x['Mbps']))<1e-6
            assert 0<=float(x['BER'])<=1 and 0<=float(x['ber2Pct'])<=float(x['ber3Pct'])<=100 and 0<=float(x['losPct'])<=100
            target=ref[r].count('-')-1
            x.update(match=int(x['path']==ref[r]),missing=int(n<target),extra=int(n>target),wrong=int(n==target and x['path']!=ref[r]))
            ds[s,k,m]=x
    return ds
def summary(ds,ss,k,m):
    a=[ds[s,k,m] for s in ss]
    return dict(n=len(a),**{f:sum(int(x[f]) for x in a) for f in ['match','missing','extra','wrong','pingpong']},**{f:mean(float(x[f]) for x in a) for f in ['BER','Mbps','rate','intPct']})
def gate():
    for wd,fn in [(D,'design.sha256'),(L.parent,'SHA256SUMS'),(A,'verified.lock'),(A,'raw.sha256')]:
        subprocess.run(['sha256sum','--quiet','-c',fn],cwd=wd,check=True)
    assert 'PTC_TESTS_OK' in (D/'logs/dev1.log').read_text()
    ds=get('dev')
    ss=[961000+100*r+j for r in [2,5,6] for j in [1,2,3,9,10]]
    assert set(ds)==set(product(ss,[16,32],modes)) and not list((D/'dev').glob('*.part'))
    for f in (A/'final').glob('s*.csv'):
        for x in read(f):
            if x['method']!='mapped':continue
            if x['K']=='8':assert ref[int(x['route'])]==x['path']
            if int(x['seed']) in ss and x['K'] in ('16','32'):
                y=ds[int(x['seed']),int(x['K']),'consecutive']
                for key in x:
                    if key in ('meanMs','method'):continue
                    if key=='path':assert x[key]==y[key]
                    else: assert math.isclose(float(x[key]),float(y[key]),rel_tol=1e-8,abs_tol=1e-10),(key,x[key],y[key])
    checks=[];out=[]
    def check(f,a,b,good):
        checks.append(dict(test=f,consecutive=a,algorithm2=b,passed=int(good)))
        print(f,a,b,good)
    for k in [16,32]:
        for r in [2,5,6,0]:
            z=[s for s in ss if not r or (s-961000)//100==r]
            a,b,c=[summary(ds,z,k,m) for m in modes]
            out.extend(dict(route=r,K=k,method=m,**v) for m,v in zip(modes,[a,b,c]))
            if k==32 and r:check(f'R{r}_missing32',a['missing'],b['missing'],b['missing']<a['missing'])
            if not r:
                for f in ['match','BER','Mbps','pingpong','extra']:
                    good=b[f]>a[f] if f in ['match','Mbps'] else b[f]<a[f] if f=='BER' else b[f]<=a[f]
                    check(f'{f}_{k}',a[f],b[f],good)
    for s,k in [(961201,16),(961503,16),(961509,16),(961601,32)]:
        a,b=[ds[s,k,m] for m in modes[:2]]
        check(f'{s}_{k}',a['path'],b['path'],not a['match'] and b['match'])
    # Rechecking is read-only after the original test gate was locked.
    for name,items in [('checks',checks),('summary',out)]:
        path=D/'dev'/(name+'.csv')
        if (D/'verified.lock').exists():
            assert read(path)==[{k:str(v) for k,v in x.items()} for x in items]
        else:write(path,items)
    assert all(c['passed'] for c in checks)
    prev={int(x['seed']) for p in [A/'output/runs.csv',L.parent/'reports/main_profile_all_cases.csv'] for x in read(p)}
    assert not prev & {972000+100*r+j for r in range(1,7) for j in range(1,21)}
    paths=[D/x for x in ['gate.py','design.sha256','dev/checks.csv','dev/summary.csv','logs/dev1.log']]+list(D.glob('*.m'))+[D/'workers.sh',D/'protocol.md',D/'generate.py']+list((D/'dev').glob('s*.csv'))
    content=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D))+'\n' for p in sorted(paths))
    lock=D/'verified.lock'
    if lock.exists():assert lock.read_text()==content
    else:lock.write_text(content)
if __name__=='__main__':gate()
