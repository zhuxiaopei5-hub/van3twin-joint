from paths import *
import os,subprocess,sys,concurrent.futures as cf,hashlib,json,time
P={'F2':['--fixedWifi1=1'],'R2':[],'D2':['--policy=dist'],'P2':['--policy=predict']}
for k in (4,7):
 for key,name in zip('RDP',['rssi','dist','predict']):
  P[key+str(k)]=['--policy='+name,'--windowChunks='+str(k)]
P.update(RA=['--adaptive=1'], PA=['--adaptive=1','--policy=predict'])
P['RR']=P['PA']+['--probeMode=2']
P['J']=P['PA']+['--probeMode=1']
P['D7Q']=P['D7']+['--probeMode=1']
P['P7Q']=P['P7']+['--probeMode=1']
P['R7Q']=P['R7']+['--probeMode=1']
P={name:P[name] for name in ('J','D7Q','R7','R7Q','R2','D7')}
for base in ['J','D7Q','R7','R7Q','D7']:
 P[base+'C']=P[base]+['--rescue=2']
P['JB']=P['J']+['--rescue=1']
P['JS']=P['J']+['--rescue=3']
P={'JC':P['JC'],'Home':P['JC']+['--pin=1']}
groups={'independent':[(l,i,k) for l in (8,0) for i in range(6,11) for k in P]}
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def run(arg):
 l,i,k=arg
 out=HERE/'ablation'/str(l)/str(i)/k
 out.parent.mkdir(exist_ok=True,parents=True)
 args=[str(HERE/'pinned'),'--input='+str(HERE/'input'),'--output='+str(out),'--totalFrames=65536','--run='+str(i),'--extraLossDb='+str(l)]+P[k]
 start=time.time()
 if not (out/'meta.json').exists():
  with open(out.parent/(k+'.log'),'w') as f:
   subprocess.run(args,cwd=out.parent,env=dict(os.environ,LD_LIBRARY_PATH=LIBS),stdout=f,stderr=f,check=True)
  h=sha(out/'packets.csv')
  ref=None
  if l==0 and i<=5 and k in ('F2','R2'):
   ref=json.loads((HERE/'archive.json').read_text())[str(i)+'-'+k]
   assert h==ref,(arg,h,ref)
  (out/'meta.json').write_text(json.dumps(dict(args=args,elapsed=time.time()-start,binary=sha(HERE/'pinned'),packets=h,archive=ref),indent=2))
 c=json.loads((out/'run-summary.json').read_text())['counts']
 print(l,i,k,(out/'deadline.txt').read_text().strip(),c.get('DECODE_DONE',0),c.get('PROBE_TX',0),c.get('HANDOVER',0),round(time.time()-start,1),flush=True)
if __name__=='__main__':
 Path('pin-design.json').write_text(json.dumps(dict(policies=P,groups=groups,inputs={f.name:sha(f) for f in (HERE/'input').glob('*')}),indent=1))
 for job in sys.argv[1:] or ['independent']:
  with cf.ThreadPoolExecutor(6) as ex:list(ex.map(run,groups[job]))
