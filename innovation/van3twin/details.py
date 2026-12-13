from pathlib import Path
import csv, statistics as st
def table(file):
 a=list(csv.DictReader(open(file+'.csv')))
 return {(r['loss'],r['policy']):r for r in a}
def out(file):
 for (l,k),r in table(file).items():
  print(l,k,r['completed'],*[round(float(r[x]),2) if r[x] else '-' for x in 'decoded_pct goodput unique_pct finish_s switch probe ctrl_bytes p95_ms size4 repairs topups data_tx_mb eff'.split()])
if __name__=='__main__':out('extra_summary')
