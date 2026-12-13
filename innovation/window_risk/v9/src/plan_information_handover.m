function plan=plan_information_handover(st,belief,cfg,p,bank)
% Paired net-payload planning. Only public state and delivered reports enter.
% Confidence describes a declared predictive model, not global safety.
forbidden={'geo','h_snr','los','truePosition','future','TintIsac','rsrp_cb'};
assert(~any(isfield(st,forbidden)),'lbs:PrivatePlannerInput','Private simulator data passed to planner');
c=cfg.innovation;H=c.horizon;times=0:cfg.dT:H;nt=numel(times);ng=size(st.G,1);N=c.worlds;
positions=st.position+st.velocity*times;
b=predict_link_belief('predict',belief,positions,st.time+times,st.G,st.psi,cfg);
[z1,z2]=worldNormals(N,ng,c.sampleSeed);snr=zeros(N,ng,nt);
for k=1:nt
 rho=exp(-times(k)/max(.1,c.residualTimeScale));
 snr(:,:,k)=b.mean(:,k).'+b.levelStd(:,k).'.*(rho*z1+sqrt(1-rho^2)*z2);
end
success=innovation_link_success(snr,b.fadingStd,p,bank);
grid=innovation_packet_grid(cfg,p,bank,st.time,st.time+H);
keep=grid.finish<=st.time+H+1e-10;fields=fieldnames(grid);for k=1:numel(fields),grid.(fields{k})=grid.(fields{k})(keep);end
grid.start=grid.start-st.time;grid.finish=grid.finish-st.time;capacity=sum(grid.tbs)/H;
actions=struct('kind','incumbent','target',0,'delay',0);
referencePath=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),cfg);
distance=sqrt(sum((st.G-[st.position+st.velocity*H;cfg.hUE].').^2,2));[~,order]=sort(distance);
candidates=order(order~=st.serving);candidates=candidates(1:min(c.maxCandidates,numel(candidates)));
if st.distanceCandidate>0
 candidates=unique([st.distanceCandidate;candidates(:)],'stable');
 if ~isfield(st,'retentionHealthy') || st.retentionHealthy
  actions(end+1)=struct('kind','defer','target',st.distanceCandidate,'delay',0);
 end
end
for site=candidates(:).'
 if st.time+c.computeDelay-belief.time(site)<=c.probeMaxAge
  actions(end+1)=struct('kind','switch','target',site,'delay',c.computeDelay); %#ok<AGROW>
 end
end
if st.distanceCandidate>0
 basePath=referencePath;
 if ~isempty(basePath.events) && basePath.events(1,1)>=c.computeDelay
  for delay=c.timingDelays(2:end)
   executionDelay=basePath.events(1,1)+delay;
   if st.time+executionDelay-belief.time(st.distanceCandidate)<=c.probeMaxAge
    actions(end+1)=struct('kind','switch','target',st.distanceCandidate,'delay',executionDelay); %#ok<AGROW>
   end
  end
 end
end
values=zeros(N,numel(actions));outages=values;paths=cell(1,numel(actions));
for k=1:numel(actions)
 paths{k}=rollout_dist_reference(st,actions(k),cfg);
 [values(:,k),outages(:,k)]=score(paths{k},grid,success,cfg,zeros(0,2));
end
[base,baseOut]=score(referencePath,grid,success,cfg,zeros(0,2));
incumbent=values(:,1);incumbentOut=outages(:,1);penalty=zeros(1,numel(actions));
for k=2:numel(actions)
 different=paths{k}.terminalServing~=referencePath.terminalServing || paths{k}.terminalProtocol~=referencePath.terminalProtocol || ...
  paths{k}.terminalServing~=paths{1}.terminalServing || paths{k}.terminalProtocol~=paths{1}.terminalProtocol;
 penalty(k)=different*capacity*c.terminalSeconds;
end
delta=values-base;improvement=values-incumbent;
gainDIST=mean(delta,1)-c.confidenceZ*std(delta,0,1)/sqrt(N)-penalty;
gainIncumbent=mean(improvement,1)-c.confidenceZ*std(improvement,0,1)/sqrt(N)-penalty;
gain=min(gainDIST,gainIncumbent);
risk=mean(outages-baseOut,1)+c.confidenceZ*std(outages-baseOut,0,1)/sqrt(N);
riskIncumbent=mean(outages-incumbentOut,1)+c.confidenceZ*std(outages-incumbentOut,0,1)/sqrt(N);
safe=gain>c.minimumGainBits & risk<=1e-10 & riskIncumbent<=1e-10;safe(1)=true;gain(1)=0;
% Monte Carlo standard error controls approximation of a mean; it does not
% make adverse model outcomes safe. Direct interventions must also improve
% the lower predictive tail relative to BOTH continuations.
weights=ones(N,1)/N;
for k=2:numel(actions)
 tail=min(innovation_lower_tail(delta(:,k),weights,c.riskTailFraction), ...
  innovation_lower_tail(improvement(:,k),weights,c.riskTailFraction))-penalty(k);
 safe(k)=safe(k) && tail>=0;
end
masked=gain;masked(~safe)=-inf;[best,bestIndex]=max(masked);
plan=struct('kind',actions(bestIndex).kind,'target',actions(bestIndex).target,'delay',actions(bestIndex).delay, ...
 'predictedGainBits',mean(delta(:,bestIndex)),'gainLowerBits',gain(bestIndex), ...
 'gainVsDISTLowerBits',gainDIST(bestIndex),'gainVsIncumbentLowerBits',gainIncumbent(bestIndex), ...
 'outageDifferenceUpperSeconds',risk(bestIndex),'netInformationValueBits',0, ...
 'probeStart',inf,'probeFinish',inf,'probeDelivery',inf,'reason','baseline', ...
 'baselineExpectedBits',mean(base),'chosenExpectedBits',mean(values(:,bestIndex)), ...
 'terminalPenaltyBits',penalty(bestIndex),'candidateCount',numel(candidates),'worlds',N,'validUntil',st.time+H, ...
 'riskTailFraction',c.riskTailFraction, ...
 'reportEdges',[-inf 8 9.5 11 14 inf],'servingReportEdges',[-inf 8 11 14 inf], ...
 'branchKind',{{}},'branchTarget',[],'branchDelay',[],'reportCache',struct([]));
if bestIndex>1,plan.reason='paired-net-payload';else,plan.kind='baseline';end
budget=c.probeBudgetFraction*innovation_capacity(cfg,p,bank,st.time)-st.spentProbeBits;
if st.pendingProbe || st.time<c.decisionWarmup,return;end
% Compare immediate measurement with a confirmation close to the incumbent's
% next predicted handover; no future channel or future budget is accessed.
requests=st.time+c.computeDelay;
if ~isempty(paths{1}.events)
 eventTime=paths{1}.events(1,1);
 near=st.time+max(c.computeDelay,eventTime-c.probeDelay-c.probeDuration-c.probeLeadSeconds);
 if near>requests+.005,requests(end+1)=near;end
end
if strcmp(c.queryPolicy,'fixed'),requests=requests(end);end
for requested=requests
 [pa,pb,cost]=innovation_probe_slot(requested,cfg,p,bank);
 if ~isfinite(pa) || cost>budget+1e-6,continue;end
 [~,delivery]=innovation_next_ul(pb+c.probeDelay,cfg);wait=delivery-st.time+c.reportDecisionDelay;if wait>=H,continue;end
 after=struct('kind','resume','target',0,'delay',wait,'activationDelay',pa-st.time,'endDelay',H);
 if st.distanceCandidate>0,after(end+1)=struct('kind','probe_defer','target',st.distanceCandidate,'delay',wait,'activationDelay',pa-st.time,'endDelay',H);end
 for site=candidates(:).',after(end+1)=struct('kind','switch','target',site,'delay',wait,'activationDelay',pa-st.time,'endDelay',H);end %#ok<AGROW>
 holdIndex=0;briefSeconds=min(c.evidenceHoldSeconds,max(0,c.probeMaxAge-(delivery-pb)-c.reportDecisionDelay));
 if st.distanceCandidate>0 && briefSeconds>0
  after(end+1)=struct('kind','brief_defer','target',st.distanceCandidate,'delay',wait,'activationDelay',pa-st.time,'endDelay',wait+briefSeconds);
  holdIndex=numel(after);
 end
 postValues=zeros(N,numel(after));postOut=postValues;postPenalty=zeros(1,numel(after));
 for k=1:numel(after)
  path=rollout_dist_reference(st,after(k),cfg);
  [postValues(:,k),postOut(:,k)]=score(path,grid,success,cfg,[pa pb]-st.time);
  different=path.terminalServing~=referencePath.terminalServing || path.terminalProtocol~=referencePath.terminalProtocol || ...
   path.terminalServing~=paths{1}.terminalServing || path.terminalProtocol~=paths{1}.terminalProtocol;
  postPenalty(k)=different*capacity*c.terminalSeconds;
 end
 kProbe=min(nt,max(1,round((pb-st.time)/cfg.dT)+1));kServing=min(nt,max(1,round(wait/cfg.dT)+1));
 currentLatent=snr(:,st.serving,kServing);currentNoise=sqrt(c.servingNoiseStd^2+b.fadingStd(st.serving,kServing)^2);
 for site=candidates(:).'
  if st.time-st.lastProbe(site)<c.probeCooldown,continue;end
  if strcmp(c.queryPolicy,'fixed') && (site~=st.distanceCandidate || st.time+wait-belief.time(site)<=c.probeMaxAge),continue;end
  latent=snr(:,site,kProbe);sd=sqrt(c.probeNoiseStd^2+b.fadingStd(site,kProbe)^2);
  allowed=true(1,numel(after));if holdIndex>0,allowed(holdIndex)=false;end
  for a=1:numel(after)
   if strcmp(after(a).kind,'switch')
    target=after(a).target;allowed(a)=target==site || st.time+wait-belief.time(target)<=c.probeMaxAge;
   end
  end
  cache=struct('currentLatent',currentLatent,'currentNoise',currentNoise,'neighbourLatent',latent,'neighbourNoise',sd, ...
   'values',postValues,'outages',postOut,'penalty',postPenalty,'allowed',allowed, ...
   'base',base,'baseOut',baseOut,'incumbentOut',incumbentOut,'actions',after,'decisionTime',st.time);
  if site==st.distanceCandidate && holdIndex>0
   cache.fallback=innovation_fallback_cache(cfg,p,bank,b.fadingStd(st.serving,kServing),b.fadingStd(site,kProbe),holdIndex);
  end
  cache=innovation_prepare_cache(cache);
  % Four tensor-product two-point Gaussian quadrature observations per
  % latent world. The SAME continuous posterior selector runs at delivery.
  obsCurrent=currentLatent+currentNoise*[-1 -1 1 1];
  obsNeighbour=latent+sd*[-1 1 -1 1];
  chosen=innovation_report_choice(cache,obsCurrent(:),obsNeighbour(:),cfg);
  index=sub2ind(size(postValues),repmat((1:N)',4,1),chosen);
  value=mean(reshape(postValues(index),N,4),2);out=mean(reshape(postOut(index),N,4),2);
  terminal=mean(postPenalty(chosen));
  d=value-base;di=value-incumbent;
  lowerDIST=mean(d)-c.confidenceZ*std(d)/sqrt(N)-terminal;
  lowerIncumbent=mean(di)-c.confidenceZ*std(di)/sqrt(N)-terminal;lower=min(lowerDIST,lowerIncumbent);
  upper=mean(out-baseOut)+c.confidenceZ*std(out-baseOut)/sqrt(N);
  upperIncumbent=mean(out-incumbentOut)+c.confidenceZ*std(out-incumbentOut)/sqrt(N);
  evsi=mean(value)-terminal-max(mean(values(:,safe),1)-penalty(safe));
  if strcmp(c.queryPolicy,'fixed') || (lower>best+c.minimumGainBits && upper<=1e-10 && upperIncumbent<=1e-10 && evsi>0)
   best=lower;plan.kind='probe';plan.target=site;plan.delay=0;
   plan.predictedGainBits=mean(d);plan.gainLowerBits=lower;plan.outageDifferenceUpperSeconds=upper;
   plan.gainVsDISTLowerBits=lowerDIST;plan.gainVsIncumbentLowerBits=lowerIncumbent;
   plan.netInformationValueBits=evsi;plan.probeStart=pa;plan.probeFinish=pb;plan.probeDelivery=delivery;
   plan.reason='continuous-joint-report-value';plan.chosenExpectedBits=mean(value);plan.terminalPenaltyBits=terminal;
   plan.reportCache=cache;
  end
 end
end
end

function [value,outage]=score(path,g,prob,cfg,gaps)
N=size(prob,1);nt=size(prob,3);ng=size(prob,2);cell=zeros(size(g.start));
for j=1:size(path.segments,1)
 s=path.segments(j,:);valid=g.start>=s(1)-1e-10 & g.finish<=s(2)+1e-10;cell(valid)=s(3);
end
for j=1:size(gaps,1),cell(g.start<gaps(j,2)-1e-10 & g.finish>gaps(j,1)+1e-10)=0;end
bin=min(nt,max(1,floor((g.start+1e-10)/cfg.dT)+1));
nw=round(cfg.innovation.horizon/cfg.innovation.qualityWindow);windows=zeros(N,nw);scheduled=zeros(1,nw);
for w=1:nw
 mask=g.finish>(w-1)*cfg.innovation.qualityWindow+1e-10 & g.finish<=w*cfg.innovation.qualityWindow+1e-10;
 scheduled(w)=sum(g.tbs(mask));
 for kind=1:3
  good=mask & cell>0 & g.kind==kind;if ~any(good),continue;end
  index=sub2ind([ng nt],cell(good),bin(good));weights=accumarray(index,g.tbs(good),[ng*nt 1]);
  x=reshape(prob(:,:,:,kind),N,ng*nt);windows(:,w)=windows(:,w)+x*weights;
 end
end
value=sum(windows,2);outage=sum(windows<cfg.innovation.qualityCapacityFraction*scheduled-1e-6,2)*cfg.innovation.qualityWindow;
end
function y=normalCDF(x),y=.5*erfc(-x/sqrt(2));end
function [a,b]=worldNormals(n,g,seed)
persistent cacheA cacheB cacheKey
key=[n g seed];if isempty(cacheKey) || ~isequal(key,cacheKey)
 r=RandStream('mt19937ar','Seed',seed);cacheA=randn(r,n,g);cacheB=randn(r,n,g);cacheKey=key;
end
a=cacheA;b=cacheB;
end
