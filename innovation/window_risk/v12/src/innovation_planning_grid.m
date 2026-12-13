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
g.prefixUpper(1)=sum(past.tbs(completed));g.start=g.start-now;g.finish=g.finish-now;
end
