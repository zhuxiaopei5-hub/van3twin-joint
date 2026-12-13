from run3 import *
import collections,statistics as st, csv, math
N=65536
def save(path,rows):
 with open(str(path)+'.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def analyze(tup):
 loss,i,k=tup
 d=HERE/'ablation'/str(loss)/str(i)/k
 m=json.loads((d/'meta.json').read_text())
 assert m['packets']==sha(d/'packets.csv') and m['binary']==sha(HERE/'pinned')
 if False:assert m['packets']==m['archive']
 counts=collections.Counter(json.loads((d/'run-summary.json').read_text())['counts'])
 replay={};prev=-1
 for row in csv.DictReader(open(d/'decisions.csv')):
  t=float(row['t']);a=int(row['site']);seq=int(row['seq'])
  assert float(row['pose_time'])<=t and seq>prev
  if a:assert 0<t-float(row['probe_time'])<.35001 and float(row['rssi'])>=-85
  assert int(row['poll_bits']).bit_count()<=2
  prev=seq;replay[seq]=row
 directed="--probeMode=1" in P[k]; coded=any(x.startswith("--rescue=") for x in P[k]); tops=set()
 direct=set();lats=[];blocks=set();complete=None;first=None;spans=[];changes=[];repairs=issued=decoded=0
 targets=[];known={};polls={};rxpolls={};controls=[];grantLag=[]
 with (d/'packets.csv').open('rb') as f:
  next(f)
  for line in f:
   event=line.split(b',',2)[1]
   if event==b'WIFI_TX' and first is None:first=float(line.split(b',')[0])
   if event==b'PARITY_TX' and coded:
    y=line.split(b',');j=int(y[6])
    if j>=82:
     pair=int(y[10]),j
     assert pair not in tops
     tops.add(pair)
   if event not in (b'WIFI_RX',b'OBJECT_COMPLETE',b'DECODE_DONE',b'WIRE_TX',b'POLL_TX',b'PC5_RX',b'PROBE_TX',b'WIRE_RX'):continue
   z=line.decode().strip().split(',');t=float(z[0]);seq=int(z[6]);site=int(z[13]);kind=int(z[3]);n=int(z[5])
   if event==b'PC5_RX' and kind==3:
    assert int(z[12])==32 and int(replay[seq]['site'])==site&7 and int(replay[seq]['poll_bits'])==site>>3
    known[seq]=t
   if event==b'POLL_TX':
    assert known[seq-2]<=t and (int(replay[seq-2]['poll_bits'])&(1<<(n-2)))
    polls[(n,seq)]=t
   if event==b'WIRE_RX' and kind==9:
    assert polls[(n,seq)]<t;rxpolls[(n,seq)]=t
   if event==b'PROBE_TX' and seq>=2 and (directed or k=='RR'):
    assert rxpolls[(int(z[4]),seq)]<t
   if event==b'WIRE_TX' and site:
    assert known[seq]<=t and (k=='Home' and kind==8 or n==int(replay[seq]['site']))
    if not changes or changes[-1]!=n:changes.append(n)
    if kind==5:
     size=int(z[9]);base=int(z[10]);K=int(replay[seq]['blocks'])
     assert base==issued and size==min(600*K,N-issued)
     spans.append(K);issued+=size;targets.append(n)
     grantLag.append(float(z[11]))
    else:
     assert kind==8;repairs+=1
     if coded:assert 0<((seq>>3)&1023)<=600 and seq//8192==int(replay[seq]['tick'])
    controls.append(dict(loss=loss,run=i,policy=k,time_s=t,obu_seq=seq,wifi=n-1,kind=kind,offset_or_group=z[10],size_or_mask=z[9],proposal=replay[seq]['blocks']))
   if event==b'WIFI_RX':
    assert seq not in direct;direct.add(seq)
    if t<=22.5:lats.append(float(z[11]))
   if event==b'DECODE_DONE' and t<=22.5:
    base=int(z[10]);assert base not in blocks and base%600==0;blocks.add(base)
    decoded+=min(600,N-base)
   if event==b'OBJECT_COMPLETE':complete=t
 unique=int((d/'deadline.txt').read_text())
 assert decoded<=unique<=issued<=N and (decoded==N)==bool(complete and complete<=22.5)
 assert len(direct)+counts['fec_recovered']==counts['unique_frames']
 assert len(changes)-1==counts['HANDOVER'] and len(polls)==counts['POLL_TX']
 if directed or k=='RR':assert counts['PROBE_TX']==10+len(polls)
 def pct(a):return 100*a/N
 def rate(a):return a*2176*8/(22.5-3.16)/1e6
 lats.sort()
 return dict(loss=loss,run=i,policy=k,decoded=decoded,decoded_pct=pct(decoded),goodput=rate(decoded),unique=unique,unique_pct=pct(unique),unique_mbps=rate(unique),finish=int(decoded==N),finish_s=complete or '',switch=counts['HANDOVER'],aba=sum(a==b for a,b in zip(changes,changes[2:])),probe=counts['PROBE_TX'],poll=counts['POLL_TX'],pc5=counts['PC5_TX'],wire=counts['WIRE_TX'],topups=len(tops),txframes=counts['WIFI_TX']+counts['PARITY_TX']+counts['TAIL_TX'],data_tx_mb=2208*(counts['WIFI_TX']+counts['PARITY_TX']+counts['TAIL_TX'])/1e6,source_tx=counts['WIFI_TX'],parity_tx=counts['PARITY_TX'],tail_tx=counts['TAIL_TX'],eff=100*decoded*2176/(2208*(counts['WIFI_TX']+counts['PARITY_TX']+counts['TAIL_TX'])),ctrl_bytes=48*counts['PROBE_TX']+32*(counts['POLL_TX']+counts['WIRE_TX']+counts['PC5_TX']),p95_ms=lats[math.ceil(.95*len(lats))-1],grants=len(spans),size4=spans.count(4),size7=spans.count(7),repairs=repairs,issued=issued,fec_end=counts['fec_recovered'],direct_dead=len(lats),end_frames=counts['unique_frames'],old_mbps=counts['unique_frames']*2176*8/((complete or 22.5)-first)/1e6,seq='-'.join(str(j-1) for j in changes),packets_sha=m['packets'],archive_sha=m['archive'] or ''),controls
def make_tables(rows):
 summary=[];deltas=[]
 for loss in [0,8]:
  for name in P:
   sub=[r for r in rows if r['loss']==loss and r['policy']==name]
   if not sub:continue
   assert len(sub)==5
   a=dict(loss=loss,policy=name,n=len(sub),completed=sum(x['finish'] for x in sub))
   for key in list(sub[0])[3:-3]:
    nums=[r[key] for r in sub if r[key]!=''];a[key]=st.mean(nums) if nums else ''
   summary.append(a)
   for r in sub:
    j=next(z for z in rows if z['loss']==loss and z['policy']=='JC' and z['run']==r['run'])
    deltas.append(dict(loss=loss,run=r['run'],baseline=name,**{s:j[s]-r[s] for s in ['decoded_pct','goodput','unique_pct','finish','switch','probe','poll','ctrl_bytes','p95_ms','repairs']}))
 save('pin_summary',summary);save('pin_paired_deltas',deltas)
if __name__=='__main__':
 tasks=[(l,i,k) for l in ([0] if 'main' in sys.argv else [0,8]) for i in range(6,11) for k in P]
 with cf.ProcessPoolExecutor(4,mp_context=__import__("multiprocessing").get_context("fork")) as pool:res=list(pool.map(analyze,tasks))
 rows=[a for a,b in res];save('pin_runs',rows);save('pin_grants',[c for a,b in res for c in b]);make_tables(rows)
 print('Verified',len(rows),'runs with',sum(len(b) for a,b in res),'non-stop commands')
