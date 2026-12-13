function schedules=paper_resource_schedule(cfg)
%PAPER_RESOURCE_SCHEDULE Literal figures plus explicitly optimistic bounds.
% Time zero is the beginning of a PDSCH DRX-OnDuration, 10ms after SS burst.
N=round(cfg.resource.period/cfg.slot);assert(abs(N*cfg.slot-cfg.resource.period)<1e-12);
k=(0:N-1)';time=k*cfg.slot;pat=cfg.tddPattern;
isD=pat(mod(k,numel(pat))+1)=='D';isD=isD(:);
on=mod(time+1e-12,cfg.resource.drxCycle)<cfg.resource.onDuration-1e-12;
data=time>=cfg.resource.pdschStart-1e-12 & time<cfg.resource.pdschStart+cfg.resource.onDuration-1e-12;
ss=time>=cfg.resource.ssStart-1e-12 & time<cfg.resource.ssStart+cfg.resource.ssDuration-1e-12;
names={'figure_pdsch','on_duration_upper','always_active_upper'};
masks=[isD & on & data & ~ss,isD & on,isD];
schedules=struct([]);
for j=1:3
 mask=masks(:,j);entry=struct('name',names{j},'isUpperBound',j>1,'mask',mask, ...
  'prefix',[0;cumsum(mask)],'slot',cfg.slot,'period',cfg.resource.period, ...
  'slotsPerPeriod',N,'dataSlotsPerPeriod',sum(mask),'drxOnSlotsPerPeriod',sum(on), ...
  'ssReservedDownlinkSlots',sum(isD & on & ss),'offDownlinkSlots',sum(isD & ~on), ...
  'uplinkSlotsPerPeriod',sum(pat(mod(k,numel(pat))+1)=='U'), ...
  'specialSlotsPerPeriod',sum(pat(mod(k,numel(pat))+1)=='S'));
 if isempty(schedules),schedules=entry;else,schedules(j)=entry;end
end
end
