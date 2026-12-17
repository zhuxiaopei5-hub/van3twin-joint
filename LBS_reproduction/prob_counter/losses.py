"""Post hoc accounting using loss terms from the frozen PHY, without any new decisions."""
from recheck import *
import sys
def losses(folder):
    dat=read(folder/'runs.csv')
    db={(int(x['seed']),int(x['K']),x['method']):x for x in dat}
    seeds=sorted({s for s,k,m in db})
    rows=[]
    for k in [16,32]:
        for b in ['consecutive','valid_sum','DIST']:
            for group in ['all','matched','missing','different']:
                def chosen(s):
                    x=db[s,k,b]
                    return group=='all' or (group=='matched' and int(x['match'])) or (group=='missing' and int(x['missing'])) or (group=='different' and not int(x['match']) and not int(x['missing']))
                ss=[s for s in seeds if chosen(s)]
                if not ss:continue
                def avg(m,f):
                    return mean(float(db[s,k,m][f])/(1e6*float(db[s,k,m]['seconds']) if f in ('gapLost','crcLost') else 1) for s in ss)
                u='algorithm2'
                crc=avg(b,'crcLost')-avg(u,'crcLost')
                gap=avg(b,'gapLost')-avg(u,'gapLost')
                d=avg(u,'Mbps')-avg(b,'Mbps')
                assert abs(crc+gap-d)<1e-6
                rows.append(dict(K=k,baseline=b,group=group,n=len(ss),crcSavingMbps=crc,interruptionSavingMbps=gap,netMbps=d,contributionMbps=d*len(ss)/len(seeds)))
    for k in (16,32):
        for b in ['consecutive','valid_sum','DIST']:
            sel=[z for z in rows if z['K']==k and z['baseline']==b]
            assert sum(z['n'] for z in sel[1:])==len(seeds)
            assert abs(sum(z['contributionMbps'] for z in sel[1:])-sel[0]['netMbps'])<1e-6
    write(folder/'losses.csv',rows)
if __name__=='__main__':losses(D/('tmp/preview' if '--preview' in sys.argv else 'output'))
