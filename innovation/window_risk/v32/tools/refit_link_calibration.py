#!/usr/bin/env python3
"""Refit the declared unclassified-neighbour prior from existing 720xxx reports."""
from pathlib import Path
from collections import defaultdict
import csv,math,statistics,json,hashlib
root=Path(__file__).resolve().parent.parent;folder=root/'experiments/calibration';path=folder/'link_observations.csv'
groups=defaultdict(list)
for r in csv.DictReader(path.open()):groups[tuple(r[x] for x in ['dataset','regime','route','seed','cell'])].append(r)
variances=[];reports=0
for rows in groups.values():
 rows.sort(key=lambda x:float(x['acquiredTime']));reports+=len(rows)
 for j in range(0,len(rows)-15,12):
  q=rows[j:j+16];times=[float(x['acquiredTime']) for x in q]
  if any(b-a>.042 for a,b in zip(times,times[1:])):continue
  y=[float(x['snr'])+21*math.log10(float(x['distance'])) for x in q]
  delta=[b-a for a,b in zip(y,y[1:])];median=statistics.median(delta);mad=statistics.median(abs(x-median) for x in delta)
  variances.append(max(1,(1.4826*mad)**2/2-statistics.mean(float(x['variance']) for x in q)))
variances.sort();old=json.loads((folder/'link_model.json').read_text());old.update(
 fadingPriorVariance=variances[math.ceil(.90*len(variances))-1],selectionQuantile=.90,windows=len(variances),reports=reports,
 observationSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
 method='90th percentile of within-window robust first-difference fading variance for initially unclassified neighbours; numerical fit uses only reserved calibration reports')
(folder/'link_model.json').write_text(json.dumps(old,indent=2)+'\n')
print(json.dumps({'fadingStd':math.sqrt(old['fadingPriorVariance']),'windows':len(variances),'reports':reports,'quantile':.90}))
