function [start,finish]=innovation_next_ul(t,cfg)
q=ceil(t/cfg.slot-1e-9);pat=cfg.tddPattern;
for k=0:3*numel(pat)
 if pat(mod(q+k,numel(pat))+1)=='U'
  start=(q+k)*cfg.slot;finish=start+cfg.slot*cfg.innovation.reportSymbols/14;return;
 end
end
error('lbs:NoUplink','No UL allocation for an observation report');
end
