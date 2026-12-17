from pathlib import Path
d=Path(__file__).resolve().parent
s=(d.parent/'run_prob.m').read_text()
for a,b in [('function res=run_prob(', 'function res=trace_prob('),('rec.counter(q)=max(decision.ptc,decision.dtc);','rec.counter(q)=decision.ptc;')]:
    assert s.count(a)==1
    s=s.replace(a,b)
(d/'trace_prob.m').write_text(s.rstrip()+'\n')
