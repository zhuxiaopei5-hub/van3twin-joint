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
def gate():
    rows=[x for p in sorted((D/'dev').glob('s*.csv')) for x in read(p)]
    regular=[40000+r*100+j for r in (1,2,5,6) for j in (1,2)]
    failures=[40216,40203,40511]
    keys=set(product(regular,['A3_1dB','A3_3dB','filtered_1dB','filtered_3dB'],[0,16]))|set(product(regular+failures,['original','mapped'],[16]))
    db={(int(x['seed']),x['method'],int(x['K'])):x for x in rows}
    assert set(db)==keys and len(db)==len(rows)
    assert 'SAMPLING_FILTER_ROTATION_CAUSALITY_OK' in (D/'logs/dev1.log').read_text()
    def avg(a,k,f):return mean(float(db[i,a,k][f]) for i in regular)
    checks=[]
    def check(tag,x,y,ok):
        checks.append(dict(test=tag,old=x,new=y,passed=int(ok)))
        print(tag,round(x,7),round(y,7),ok)
    for off in ['1dB','3dB']:
        a='A3_'+off
        for f,t in [('rate','handoverRate'),('intPct','interruptionPercent')]:
            def err(b,k):return abs(avg(b,k,f)-paper[a,k,t])
            x,y=[err(b,0) for b in [a,'filtered_'+off]]
            check(a+f+'_abs_0',x,y,y<=.5*x)
            x,y=[mean(err(b,k) for k in [0,16]) for b in [a,'filtered_'+off]]
            check(a+f+'_mae',x,y,y<x)
    for i in failures:
        x,y=[float(db[i,b,16]['BER']) for b in ('original','mapped')]
        check('BER_'+str(i),x,y,y<x)
    for f,t in [('BER','BER'),('Mbps','throughputMbps')]:
        x,y=[avg(b,16,f) for b in ('original','mapped')]
        z=paper['PROB',16,t]
        check(f,x,y,abs(y-z)<abs(x-z))
    x,y=[avg(b,16,'pingpong') for b in ('original','mapped')]
    check('PP',x,y,y<=x)
    x,y=[sum(db[i,b,16]['nHO']=='3' for i in [40601,40602]) for b in ('original','mapped')]
    check('R6',x,y,y>=1)
    write(D/'dev/checks.csv',checks)
    if not all(x['passed'] for x in checks):sys.exit(1)
    files=list(D.glob('*.m'))+[D/'workers.sh']+[D/'gate.py',D/'make.py',D/'protocol.md']+list((D/'dev').glob('s*.csv'))+[D/'dev/checks.csv',D/'logs/dev1.log']
    content=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D))+'\n' for p in sorted(files))
    lock=D/'verified.lock'
    if lock.exists():assert lock.read_text()==content
    else:lock.write_text(content)
if __name__=='__main__':gate()
