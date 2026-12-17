from pathlib import Path
D=Path(__file__).resolve().parent
A=D.parent/'alignment'
def replace(s,a,b):
    assert s.count(a)==1
    return s.replace(a,b)
s=(A/'map_policy.m').read_text()
s=replace(s,"o=paper_ptc('step',f.ptc,p,directionTarget,valid,K,cfg.paper.counterConvention);f.ptc=o{1};candidate=o{2};","[f.ptc,candidate]=ptc_step(f.ptc,p,directionTarget,valid,K,cfg.paper.counterConvention);")
s=replace(s,'candidate=0;reason=0;', 'valid=false;candidate=0;reason=0;')
s=replace(s,"'ptc',max(f.ptc.counts)","'validNow',valid,'ptc',f.ptc.counts(man)")
(D/'map_policy.m').write_text(s)
s=(A/'run_prob.m').read_text()
s=replace(s,"rec.counter=zeros(1,Ni*nb);","rec.counter=zeros(1,Ni*nb);rec.trace=zeros(8,Ni*nb);")
s=replace(s,"rec.counter(q)=max(decision.ptc,decision.dtc);","""rec.counter(q)=decision.ptc;
    rec.trace(:,q)=[s;decision.dominantModel;decision.directionTarget;decision.validNow;policy.ptc.counts;candidate];
    if candidate>0,assert(decision.validNow && decision.ptc>=max(1,K) && decision.directionTarget==candidate);end
    """)
(D/'run_prob.m').write_text(s.rstrip()+'\n')
