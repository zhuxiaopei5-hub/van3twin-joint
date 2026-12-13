function bits=innovation_capacity(cfg,p,bank,t)
% Exact completed-packet capacity. Cost does not grow with episode age.
% Only the deterministic resource calendar is cached, never channel values.
persistent lastKey calendar
if t<=0,bits=0;return;end
indices=[3 1 4];tb=zeros(1,3);fractions=cell(1,3);
for k=1:3
 phy=bank(p.cdmGroups,indices(k));tb(k)=phy.tbs;fractions{k}=phy.allocatedSymbolFractionBySlot;
end
key={cfg.slot,p.slotsPerPeriod,p.cdmGroups,p.dMask,p.sMask,p.ssbMask,tb,fractions};
if isempty(lastKey) || ~isequaln(lastKey,key)
 period=p.slotsPerPeriod*cfg.slot;g=innovation_packet_grid(cfg,p,bank,0,2*period);
 local=round(g.start/cfg.slot);idx=mod(local,p.slotsPerPeriod)+1;duration=zeros(size(g.start));
 for k=1:3
  use=g.kind==k;duration(use)=cfg.slot*fractions{k}(idx(use));
 end
 valid=all(duration>0 & duration<=cfg.slot+1e-14);
 calendar=struct('period',period,'localSlots',local,'duration',duration,'tbs',g.tbs, ...
  'periodBits',sum(g.tbs(local<p.slotsPerPeriod)),'valid',valid);
 lastKey=key;
end
if ~calendar.valid
 g=innovation_packet_grid(cfg,p,bank,0,t);bits=sum(g.tbs(g.finish<=t+1e-10));return;
end
% Keep one complete period before the final one in the explicit suffix.
% Absolute integer slot multiplication preserves the original rounding and
% both packet endpoint tolerances, including near a period boundary.
complete=max(0,floor(t/calendar.period)-1);
q=complete*p.slotsPerPeriod+calendar.localSlots;start=q*cfg.slot;finish=start+calendar.duration;
keep=finish>1e-11 & start<t-1e-11 & finish<=t+1e-10;
bits=complete*calendar.periodBits+sum(calendar.tbs(keep));
end
