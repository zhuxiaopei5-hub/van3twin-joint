"""Check the report inputs, paired contrasts, clock trace callouts and archived results."""
from recheck import *
from collections import Counter
import numpy as np
import sys
from pypdf import PdfReader
b=D/('tmp/preview' if '--preview' in sys.argv else 'output')
dev=read(D/'output/dev_events.csv'); final=read(D/'output/final_events.csv')
a=[x for x in dev if x['K']=='32' and x['method']=='algorithm2']
assert len(a)==40 and sum(int(x['withoutValidTarget'])>0 for x in a)==31
assert sum(int(x['count'])-int(x['withoutValidTarget'])==1 for x in a)==29
for stage,expected in [('dev',670320),('final',48000)]:
    assert sum(int(x['samples']) for x in read(D/f'output/{stage}_audit.csv'))==expected
events={(int(z['K']),z['method'],int(z['order'])):z for z in final}
for m,times in [('consecutive',[7.844,18.846,31.966]),('algorithm2',[7.203,18.767,31.903])]:
    for o,t in enumerate(times,1):
        x=events[16,m,o]
        assert round(float(x['completion']),3)==t and int(x['dest'])==[3,6,9][o-1]
for m,t,c in [('consecutive',18.90125,6),('algorithm2',7.3,3),('valid_sum',7.3,3)]:
    x=events[32,m,1];assert float(x['trigger'])==t and int(x['dest'])==c
x=events[32,'algorithm2',2]
assert int(x['count'])==126 and int(x['withoutValidTarget'])==125
assert round(1000*(float(events[32,'valid_sum',2]['trigger'])-float(x['trigger'])))==159
d=np.loadtxt(D/'final/p_972601_32_consecutive.csv',delimiter=',')
assert d[d[:,0]<11,9:12].max()==20
assert len(read(D/'dev/checks.csv'))==17
raw=read(b/'runs.csv')
counts=Counter((x['seed'],x['K']) for x in raw);assert set(counts.values())=={6}
for x in read(b/'summary.csv'):
    subset=[v for v in raw if v['K']==x['K'] and v['method']==x['method']]
    assert len(subset)==int(x['n'])==sum(int(x[f]) for f in ('match','missing','extra','wrong'))
    for metric in ['BER','Mbps','rate','intPct','ber2Pct','ber3Pct','losPct','nHO']:
        assert abs(float(x[metric])-mean(float(v[metric]) for v in subset))<1e-8
for x in read(b/'contrasts.csv'):
    assert sum(int(x[f]) for f in ('positive','negative','ties'))==int(x['n'])
for x in read(b/'comparison.csv'):
    assert abs(float(x['paper'])+float(x['error'])-float(x['local']))<1e-9
pdf=PdfReader(b/'pdf/LBS_PTC.pdf');assert len(pdf.pages)==12
assert all(page.mediabox.width==1000 and page.mediabox.height==690 for page in pdf.pages)
print('Verified',len(raw),'records, chart callouts, event timings and',len(pdf.pages),'pages.')
