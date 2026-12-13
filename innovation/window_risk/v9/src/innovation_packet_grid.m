function grid=innovation_packet_grid(cfg,p,bank,a,b)
% Deterministic calendar resource grid, with exact allocation endpoints.
slot=cfg.slot;q=(max(0,floor(a/slot)-1):ceil(b/slot))';idx=mod(q,p.slotsPerPeriod)+1;
kind=zeros(size(q));kind(p.dMask(idx))=1;kind(p.sMask(idx))=2;kind(p.ssbMask(idx))=3;
keep=kind>0;q=q(keep);idx=idx(keep);kind=kind(keep);
tbs=zeros(size(q));duration=tbs;
for k=1:3
 mask=kind==k;if ~any(mask),continue;end
 if k==1,phy=bank(p.cdmGroups,3);elseif k==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 tbs(mask)=phy.tbs;duration(mask)=cfg.slot*phy.allocatedSymbolFractionBySlot(idx(mask));
end
start=q*slot;finish=start+duration;keep=finish>a+1e-11 & start<b-1e-11;
grid=struct('start',start(keep),'finish',finish(keep),'kind',kind(keep),'tbs',tbs(keep));
end
