"""Prepare public-world trajectories and separate controller-only estimate streams."""
from pathlib import Path
import csv,math,json,hashlib,bisect,statistics as st
H=Path(__file__).resolve().parent
RAW=H/'motion_raw'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def trajectory(scene,t):
    if scene=='slow':return -27.5+3*t,3.
    if scene in ('variable','stress'):
        w=2*math.pi/7.5
        return -27.5+5*t+2/w*(1-math.cos(w*t)),5+2*math.sin(w*t)
    return -27.5+5*t,5.
def scene_dir(scene):
    if scene=='stress':return RAW/'world'/'variable'
    return RAW/'world'/scene if scene in ('variable','slow','block') else H/'input'
def prepare_world(scene):
    out=scene_dir(scene)
    if out==H/'input':return
    out.mkdir(parents=True,exist_ok=True)
    for fn in ('mobility.csv','endpoints.csv','channels.csv'):
        with open(H/'input'/fn) as stream:
            it=csv.reader(stream); header=next(it);rows=list(it)
        # For fixed road and static sites the Sionna table samples the same
        # spatial links every 0.5 m. Interpolate only links involving the car.
        bykey={(round(float(r[0])*10),*r[1:4]):r for r in rows}
        with open(out/fn,'w') as stream:
            w=csv.writer(stream);w.writerow(header)
            for row in rows:
                r=row.copy();t=float(r[0])
                x,v=trajectory(scene,t)
                if t<=22.5:
                    if fn=='mobility.csv' and r[1]=='0':r[4]=str(x);r[7]=str(v)
                    if fn=='endpoints.csv' and r[2]=='0':r[3]=str(x+(.7 if r[1]=='0' else -.7))
                    if fn=='channels.csv' and '0' in r[2:4]:
                        u=round((x+27.5)*2,10)
                        i=math.floor(u);alpha=u-i
                        assert 0<=u<=225
                        a=bykey[(i,*r[1:4])];b=bykey[(i+1,*r[1:4])]
                        for j in (6,7,11,12):
                            r[j]=str((1-alpha)*float(a[j])+alpha*float(b[j]))
                        r[8:11]=(a if alpha<.5 else b)[8:11]
                        if scene=='block' and r[1]=='0' and '4' in r[2:4] and 10.5<=t<11.5:
                            r[6]=str(float(r[6])-15);r[12]=str(float(r[12])-15);r[10]='extra15dB'
                w.writerow(r)
    (out/'READY').write_text('complete\n')
def estimate_file(scene,i,method):return RAW/'estimates'/('variable' if scene=='stress' else scene)/str(i)/(method+'.csv')
def table(scene,i):
    profile=scene if scene in ('slow','variable','double') else 'nominal'
    if scene=='stress':profile='variable'
    file=RAW/'radar'/profile/f'{i}.csv'
    with file.open() as f:a=[list(map(float,row)) for row in csv.reader(f)]
    assert len(a)==1124 and all(len(r)==18 and r[17]==4 for r in a)
    return a
def generate(scene,i):
    a=table(scene,i);arrival=[r[0] for r in a];lag=.2 if scene=='delay' else 0
    results={key:[] for key in ('FD','LS','EKF','IDEAL')}
    for tick in range(194):
        now=round(3.16+.1*tick,8)
        j=bisect.bisect_right(arrival,now-lag)-1
        row=a[j];ready=row[0]+lag;t=row[1];assert j>=25 and ready<=now
        window=a[j-25:j+1]
        mean_t=st.mean(r[1] for r in window)
        vxvy=[];pos=[]
        for c in (2,3):
            mean=st.mean(r[c] for r in window)
            u=sum((r[1]-mean_t)*(r[c]-mean) for r in window)/sum((r[1]-mean_t)**2 for r in window)
            vxvy.append(u);pos.append(mean+(t-mean_t)*u)
        fd=[(row[c]-a[j-5][c])/(t-a[j-5][1]) for c in (2,3)]
        results['FD'].append([now,ready,t,*row[2:4],*fd])
        results['LS'].append([now,ready,t,*pos,*vxvy])
        results['EKF'].append([now,ready,t,*row[4:8]])
        x,v=trajectory(scene,now)
        results['IDEAL'].append([now,now,now,x,-1.75,v,0])
    for k,est in results.items():
        target=estimate_file(scene,i,k);target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('w') as f:csv.writer(f).writerows(est)
if __name__=='__main__':
    for scene in ('nominal','variable','slow','double','delay','block'):
        prepare_world(scene)
        for i in range(101,106):generate(scene,i)
    for i in range(111,141):generate('variable',i)
