function [f,trigger]=ptc_step(f,p,candidate,valid,K,mode)
% State belongs to one serving cell. Call only for an eligible observation.
if strcmp(mode,'consecutive_text') || strcmp(mode,'cumulative_algorithm')
    o=paper_ptc('step',f,p,candidate,valid,K,mode);f=o{1};trigger=o{2};return
end
assert(strcmp(mode,'algorithm2'))
[~,m]=max(p);trigger=0;
if m~=1 || (valid && candidate>0)
    f.counts(m)=f.counts(m)+1;
end
f.lastModel=m;
if f.counts(m)>=max(1,K) && valid && candidate>0
    trigger=candidate;
end
end
