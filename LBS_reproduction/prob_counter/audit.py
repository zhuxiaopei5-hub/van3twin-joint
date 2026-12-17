"""Independently replay every recorded counter and map trigger to its event log."""
from recheck import *
import numpy as np
def replay(stage):
    db=get(stage)
    files=sorted((D/stage).glob('p_*.csv')); out=[]; events=[]
    for path in files:
        _,s,k,m=path.stem.split('_',3);s=int(s);k=int(k)
        x=db.get((s,k,m))
        if x is None:continue
        a=np.loadtxt(path,delimiter=',')
        ep=path.with_name('e_'+path.name[2:])
        ev=np.loadtxt(ep,delimiter=',',ndmin=2) if ep.stat().st_size else np.zeros((0,5))
        assert len(ev)==int(x['triggered'])
        ok=a[:,5]>0
        assert a.shape==(round(float(x['seconds'])*200),13) and np.all(np.diff(a[:,0])>0)
        assert np.max(abs(a[ok,1:4].sum(axis=1)-1))<1e-8
        assert (a[ok,1:4].argmax(axis=1)+1==a[ok,6]).all()
        count=[0]*4;target=[0]*4;last=0;serving=0;pending=-1;tr=0
        peak=0;invalid=[0]*4;start=[None]*4
        for t,ps,pl,pr,up,cell,j,c,v,cs,cl,cr,y in a.tolist():
            if cell==0:
                assert t<pending+1e-9 and not y and not up
                continue
            j=int(j)
            if cell!=serving or t<pending-1e-10:
                count=[0]*4;target=[0]*4;last=0;serving=cell;invalid=[0]*4;start=[None]*4
            permit=up and t>=pending-1e-10
            if m=='consecutive' and (not permit or last!=j or not v):
                count=[0]*4;start=[None]*4
            if permit:
                if v:assert c>0 and c!=cell
                if v or (m=='algorithm2' and j!=1):
                    if m!='algorithm2' and target[j]!=c:
                        count[j]=0;start[j]=None
                    target[j]=c
                    if not count[j]:start[j]=t
                    count[j]+=1
                    invalid[j]+=int(not v)
                last=j
            assert [cs,cl,cr]==count[1:],(path,t,[cs,cl,cr],count)
            assert y==(c if permit and v and count[j]>=max(1,k) else 0),(path,t,y)
            peak=max(peak,*count)
            if y:
                trigger,cmd,pending,src,dst=ev[tr]
                assert abs(trigger-t)<1e-8 and src==cell and dst==y and trigger<cmd<pending
                events.append(dict(seed=s,K=k,method=m,order=tr+1,source=int(cell),dest=int(y),model=j,trigger=t,completion=pending,count=count[j],withoutValidTarget=invalid[j],spanMs=round((t-start[j])*1000,4)))
                tr+=1
        assert tr==len(ev)
        out.append(dict(seed=s,K=k,method=m,samples=len(a),triggers=tr,peak=peak))
    write(D/'output'/f'{stage}_events.csv',events)
    write(D/'output'/f'{stage}_audit.csv',out)
    print(stage,len(out),'traces verified',sum(z['samples'] for z in out),'samples',len(events),'triggers')
    if stage=='dev':assert len(out)==90
    else:assert len(out)==6
if __name__=='__main__':replay(sys.argv[1])
