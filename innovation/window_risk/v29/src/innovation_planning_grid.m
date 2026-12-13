function g=innovation_planning_grid(st,cfg,p,bank)
% Global QoS windows, with only already-known protocol losses in the prefix.
now=st.time;finish=now+cfg.innovation.horizon;W=cfg.innovation.qualityWindow;tol=cfg.slot*1e-8;
g=innovation_packet_grid(cfg,p,bank,now,finish);keep=g.finish<=finish+tol;
f=fieldnames(g);for k=1:numel(f),g.(f{k})=g.(f{k})(keep);end
first=floor((now+tol)/W);last=floor((finish-1e-10)/W);nw=max(1,last-first+1);
g.windowIndex=max(1,min(nw,floor((g.finish-1e-10)/W)-first+1));
g.fullRiskWindow=((first+(1:nw))*W<=finish+tol);
g.capacityBps=innovation_capacity(cfg,p,bank,W)/W;
g.riskThreshold=cfg.innovation.qualityCapacityFraction*g.capacityBps*W;
g.firstWindow=first;g.prefixUpper=zeros(1,nw);g.knownBlocked=false(size(g.start));g.initialCell=st.serving;
gaps=zeros(0,2);if isfield(st,'pastGaps'),gaps=st.pastGaps;end
assert(isempty(gaps) || all(gaps(:,2)<=now+tol),'lbs:FutureProtocolGap','Future protocol duration in planner');
past=innovation_packet_grid(cfg,p,bank,first*W,now);
completed=past.finish<=now+tol & floor((past.finish-1e-10)/W)==first;
for j=1:size(gaps,1)
 completed(past.start<gaps(j,2)-tol & past.finish>gaps(j,1)+tol)=false;
 g.knownBlocked(g.start<gaps(j,2)-tol & g.finish>gaps(j,1)+tol)=true;
end
g.prefixUpper(1)=sum(past.tbs(completed));g.prefixResourceUpper=g.prefixUpper;
if isfield(cfg.innovation,'windowRiskPlanning') && cfg.innovation.windowRiskPlanning && isfield(st,'pastServingReports')
 reports=st.pastServingReports;assert(isempty(reports) || all(reports(:,2)<=now+tol),'lbs:FutureQualityPrefix','Future report in window prefix');
 % A delivered report can estimate its own already-completed channel block.
 % Unreported blocks retain the resource upper bound, as in the legacy model.
 estimate=past.tbs;
 for j=1:size(reports,1)
  block=floor((reports(j,1)+1e-10)/cfg.dT);
  same=completed & floor((past.start+1e-10)/cfg.dT)==block;
  for kind=1:3
   if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
   probability=innovation_gaussian_success(reports(j,4),sqrt(reports(j,5)),phy);
   estimate(same & past.kind==kind)=past.tbs(same & past.kind==kind)*probability;
  end
 end
 g.prefixUpper(1)=sum(estimate(completed));
end
if isfield(cfg.innovation,'windowRiskPlanning') && cfg.innovation.windowRiskPlanning
 g.modelBin=max(1,floor((g.start+1e-10)/cfg.dT)-floor((now+1e-10)/cfg.dT)+1);
end
g.start=g.start-now;g.finish=g.finish-now;
end
