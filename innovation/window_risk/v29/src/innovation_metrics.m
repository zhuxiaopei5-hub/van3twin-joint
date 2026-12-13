function [m,windows]=innovation_metrics(S,gaps,cfg,p,bank)
base=account_throughput_profile(S,cfg,p,bank);masked=innovation_mask_gaps(S,gaps);
m=account_throughput_profile(masked,cfg,p,bank);
m.handoverLostBits=base.interruptionLostBits;m.probeLostBits=base.attemptedBits-m.attemptedBits;
assert(m.probeLostBits>=-1e-5);
assert(abs(m.scheduledBits-m.deliveredBits-m.crcLostBits-m.handoverLostBits-m.probeLostBits)<1e-3);
m.probeResourceFraction=m.probeLostBits/max(m.scheduledBits,1);
% Independent packet enumeration of window-level expected CRC payload.
roundoff=cfg.slot*1e-8; % same calendar tolerance as the frozen packet ledger
g=innovation_packet_grid(cfg,p,bank,0,S(end,2));keep=g.finish<=S(end,2)+roundoff;
f=fieldnames(g);for k=1:numel(f),g.(f{k})=g.(f{k})(keep);end
starts=masked(:,1);edges=[starts;masked(end,2)+1e-8];
row=discretize(g.start+roundoff,edges);first=find([true;diff(masked(:,3))~=0]);last=[first(2:end)-1;size(masked,1)];
run=cumsum([true;diff(masked(:,3))~=0]);runStart=masked(first,1);runEnd=masked(last,2);
valid=masked(row,3)>0 & g.start>=runStart(run(row))-roundoff & g.finish<=runEnd(run(row))+roundoff;
payload=zeros(size(g.start));dt=masked(:,2)-masked(:,1);
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 probability=zeros(size(starts));conn=masked(:,3)>0;x=masked(conn,4);
 probability(conn)=1-interp1(phy.snr_dB,phy.bler,min(max(x,phy.snr_dB(1)),phy.snr_dB(end)),'linear');
 integral=[0;cumsum(dt.*probability)];time=[starts;masked(end,2)];
 use=valid & g.kind==kind;
 exposure=interp1(time,integral,min(g.finish(use),S(end,2)),'linear')-interp1(time,integral,g.start(use),'linear');
 payload(use)=g.tbs(use).*exposure./(g.finish(use)-g.start(use));
end
assert(abs(sum(payload)-m.deliveredBits)<max(1,m.scheduledBits)*1e-9,'lbs:WindowLedger', ...
 'Window packet sum differs: enumerated %.12g, reference %.12g, delta %.12g bits',sum(payload),m.deliveredBits,sum(payload)-m.deliveredBits);
W=cfg.innovation.qualityWindow;n=floor((S(end,2)+1e-10)/W);
index=min(n+1,floor((g.finish-1e-10)/W)+1);value=accumarray(index,payload,[n+1 1]);
planned=accumarray(index,g.tbs,[n+1 1]);windows=table((0:n)'*W,value,planned,'VariableNames',{'start','deliveredBits','plannedBits'});
full=value(1:n);capacity=m.capacityMbps*1e6;
bad=full<cfg.innovation.qualityCapacityFraction*capacity*W-1e-5;
m.serviceOutageFraction=mean(bad);m.serviceOutageSeconds=W*sum(bad);
sorted=sort(full/W/1e6);m.windowP05Mbps=sorted(max(1,ceil(.05*numel(sorted))));
m.qualityFullWindows=n;m.qualityTailSeconds=S(end,2)-n*W;
m.tailDeliveredBits=value(end);m.tailScheduledBits=planned(end);
poor=poor_link_metrics(masked);names=fieldnames(poor);for k=1:numel(names),m.(names{k})=poor.(names{k});end
% Background report reservations use existing U slots, and are common to
% all policies; this is a declared protocol assumption, not free exact CQI.
m.servingReportReservations=ceil(S(end,2)/cfg.innovation.servingPeriod);
m.reservedServingULPRBSymbols=m.servingReportReservations*cfg.innovation.reportPRBs*cfg.innovation.reportSymbols;
end
