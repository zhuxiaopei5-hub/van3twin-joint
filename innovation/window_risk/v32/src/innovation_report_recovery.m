function rec=innovation_report_recovery(st,belief,current,neighbour,site,cfg,p,bank)
% A confirmed, cost-positive escape from a persistently poor current link.
% Its comparator is staying over one QoS window, not an optimistic unexecuted
% future DIST command. This is a feedback recovery rule, not a global bound.
c=cfg.innovation;rec=struct('allowed',false,'gainLowerBits',0,'sourceUpper',NaN,'targetLower',NaN);
if ~c.qualityRecovery || st.retentionHealthy || ~isfinite(current) || ~isfinite(neighbour),return;end
if st.time-belief.time(st.serving)>c.servingMaxAge || st.time-belief.time(site)>c.probeMaxAge,return;end
if c.modelDispatchTiming
 f=innovation_recovery_response_cache(st.time,cfg,p,bank,belief.variance(st.serving),belief.variance(site), ...
  sqrt(belief.fastVariance(st.serving)),sqrt(belief.fastVariance(site)),0);
 d=innovation_recovery_response(f,current,neighbour);rec=d;return;
end
sourceMargin=c.confidenceZ*sqrt(max(c.servingNoiseStd^2+c.quantizationDB^2/12,belief.variance(st.serving))+c.levelProcessDBPerSqrtSecond^2*c.qualityWindow);
targetMargin=c.confidenceZ*sqrt(max(c.probeNoiseStd^2+c.quantizationDB^2/12,belief.variance(site))+c.levelProcessDBPerSqrtSecond^2*c.qualityWindow);
source=zeros(1,3);target=source;
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 source(kind)=innovation_gaussian_success(current+sourceMargin,sqrt(belief.fastVariance(st.serving)),phy);
 target(kind)=innovation_gaussian_success(neighbour-targetMargin,sqrt(belief.fastVariance(site)),phy);
end
rec.sourceUpper=source(1);rec.targetLower=target(1);
if source(1)>=c.qualityCapacityFraction || target(1)<c.qualityCapacityFraction,return;end
g=innovation_packet_grid(cfg,p,bank,st.time,st.time+c.qualityWindow);tol=cfg.slot*1e-8;
keep=g.finish<=st.time+c.qualityWindow+tol;command=st.time+c.reportDecisionDelay+cfg.T_prepISAC;
finish=command+c.handoverInterruptionPrior;before=g.finish<=command+tol;after=g.start>=finish-tol;
for kind=1:3
 selected=keep & g.kind==kind;
 rec.gainLowerBits=rec.gainLowerBits+sum(g.tbs(selected & after))*target(kind)-sum(g.tbs(selected & ~before))*source(kind);
end
rec.allowed=rec.gainLowerBits>c.minimumGainBits;
end
