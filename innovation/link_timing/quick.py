import csv,sys
from pathlib import Path
from statistics import mean
def rows(p):
 with p.open() as f:return list(csv.DictReader(f))
def load(stage):return [x for p in sorted(Path(stage).glob('s*.csv')) for x in rows(p)]
def inspect(data):
 for k in ('16','32'):
  print('K',k)
  for r in '1234560':
   a=[x for x in data if x['K']==k and r in ('0',x['route'])]
   if not a:continue
   def avg(m,f='Mbps'):return mean([float(x[f]) for x in a if x['arm']==m])
   print(r,len(a)//len(set(x['arm'] for x in a)),*['%.4f'%(avg(m)-avg('PROB')) for m in ('DIST','direct','online')], 'pp',avg('online','pp'),'HO',avg('online','count'),avg('DIST','count'),sorted(set((x['path'],x['triggers']) for x in a if x['arm']=='online'))[:2])
if __name__=='__main__':inspect(load(sys.argv[1]))
