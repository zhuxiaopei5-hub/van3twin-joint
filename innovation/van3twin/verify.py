import statistics as st, csv, json,hashlib
from pathlib import Path
def read(name):return list(csv.DictReader(open(name+'.csv')))
db={}
for prefix,expected,folder in [('',170,'runs'),('extra_',130,'extra'),('pin_',20,'ablation')]:
 rows=read(prefix+'runs');assert len(rows)==expected
 for r in rows:
  idx=(prefix,r['loss'],r['run'],r['policy']);assert idx not in db
  db[idx]=r
  assert abs(int(r['decoded'])*2176*8/19.34/1e6-float(r['goodput']))<1e-9
  assert int(r['decoded'])<=int(r['unique'])<=int(r['issued'])<=65536
  if r['archive_sha']:assert r['archive_sha']==r['packets_sha']
  source=Path('evidence')/folder/r['loss']/r['run']/r['policy']
  if not source.exists():source=Path(folder)/r['loss']/r['run']/r['policy']
  assert json.loads((source/'meta.json').read_text())['packets']==r['packets_sha']
  if prefix=='pin_' and r['policy']=='JC':assert r['packets_sha']==db['extra_',*idx[1:]]['packets_sha']
 for a in read(prefix+'summary'):
  sub=[r for r in rows if (r['loss'],r['policy'])==(a['loss'],a['policy'])]
  assert len(sub)==5 and sum(int(r['finish']) for r in sub)==int(a['completed'])
  for name in ('decoded_pct','goodput','probe','switch','repairs','p95_ms','topups','data_tx_mb','eff','ctrl_bytes'):
   assert abs(st.mean(float(r[name]) for r in sub)-float(a[name]))<1e-8
assert sum(bool(r['archive_sha']) for r in db.values())==10
for p,h in json.load(open('design.json'))['inputs'].items():assert hashlib.sha256((Path('input')/p).read_bytes()).hexdigest()==h
print('OK',len(db),'runs, 10 archived logs, 10 repeated controls, 5 inputs')
