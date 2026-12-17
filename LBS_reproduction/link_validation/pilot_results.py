from pathlib import Path
import csv
from statistics import mean
import sys
def read(folder):
 return [x for p in sorted(Path(folder).glob('s[0-9]*.csv')) for x in csv.DictReader(p.open())]
if __name__=='__main__':
 data=read(sys.argv[1] if len(sys.argv)>1 else 'pilot')
 for v in sorted(set(x['variant'] for x in data)):
  for m in ['PROB','DIST','DIST3D','A3_1dB','A3_3dB']:
   y=[x for x in data if x['variant']==v and x['method']==m]
   if not y:continue
   print(v,m,len(y),*[round(mean(float(x[f]) for x in y),6) for f in ['Mbps','BER','ber2Pct','ber3Pct','payload2','payload3','gapMbps','crcMbps','avgBeamLoss','gt16']])
