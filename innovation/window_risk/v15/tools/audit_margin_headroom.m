function audit_margin_headroom()
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup;
source=fullfile(fileparts(root),'v12','experiments/pilot/v12');rows=struct([]);
for d=1:2
 dataset='synthetic';if d==2,dataset='osm';end
 folder=fullfile(source,[dataset '_r123456']);q=load(fullfile(folder,'checkpoint.mat'),'c');c=q.c;
 if d==1,sc=build_scenario(c);else,sc=build_osm_scenario(c);end
 for route=1:6,for j=1:2
 seed=710000+(d-1)*12+(route-1)*2+j;a=load(fullfile(folder,sprintf('trace_margin6_route%d_seed%d_VALUE.mat',route,seed)),'r');r=a.r;
 b=predict_link_belief('init',sc.nG,c);logs=r.broker.reports;publicTimes=[];missedTimes=[];
 for k=1:numel(logs)
  m=logs(k);t=m.deliveryTime;b=predict_link_belief('update',b,m,t,sc.gNB,sc.gNBpsi,c);
  if ~strcmp(m.type,'serving') || ~m.valid,continue;end
  ix=find(r.segments(:,1)<=t+1e-10&r.segments(:,2)>t+1e-10,1);if isempty(ix),continue;end
  site=r.segments(ix,3);if site==0||site~=m.cell,continue;end
  h=innovation_quality_headroom(b,site,t,sc.gNB,sc.gNBpsi,c,e.profile,e.bank);
  if h.atRisk,publicTimes(end+1)=t;if m.snr>=11,missedTimes(end+1)=t;end,end
 end
 bad=find(r.windows.deliveredBits(1:end-1)<c.innovation.qualityCapacityFraction*r.metrics.capacityMbps*1e6*c.innovation.qualityWindow-1e-5);
 before=false(size(bad));high=false(size(bad));planned=false(size(bad));
 for k=1:numel(bad)
  start=r.windows.start(bad(k));before(k)=any(publicTimes>=start-.25 & publicTimes<start);
  high(k)=any(missedTimes>=start-.25 & missedTimes<start);
  if ~isempty(r.plans),planned(k)=any([r.plans.time]>=start-.25 & [r.plans.time]<start);end
 end
 row=struct('dataset',string(dataset),'route',route,'seed',seed,'badWindows',numel(bad),'publicRiskAlerts',numel(publicTimes), ...
  'alertsWithInstantSNRAtLeast11',numel(missedTimes),'badWithEarlierRisk',sum(before),'badWithEarlierHighInstantRisk',sum(high),'badWithEarlierRootPlan',sum(planned));
 if isempty(rows),rows=row;else,rows(end+1)=row;end
 end,end
end
writetable(struct2table(rows),fullfile(root,'experiments/diagnostics/proactive_trigger_audit.csv'));disp(struct2table(rows));
end
