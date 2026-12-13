function plan=plan_information_handover(st,belief,cfg,p,bank)
% Paired net-payload planning. Only public state and delivered reports enter.
% Confidence describes a declared predictive model, not global safety.
forbidden={'geo','h_snr','los','truePosition','future','TintIsac','rsrp_cb'};
assert(~any(isfield(st,forbidden)),'lbs:PrivatePlannerInput','Private simulator data passed to planner');
c=cfg.innovation;H=c.horizon;times=0:cfg.dT:H;dispatch=double(c.modelDispatchTiming)*c.dispatchDecisionDelay;
if c.windowRiskPlanning
 phase=st.time-floor((st.time+1e-10)/cfg.dT)*cfg.dT;
 times=max(0,(0:ceil((H+phase)/cfg.dT)-1)*cfg.dT-phase);
end
nt=numel(times);ng=size(st.G,1);N=c.worlds;
[positions,motionSpread]=innovation_motion_path(st,times);
b=predict_link_belief('predict',belief,positions,st.time+times,st.G,st.psi,cfg);
if any(motionSpread>0)
 for g=1:ng
  distance=max(4,sqrt(sum((positions-st.G(g,1:2).').^2,1)+(cfg.hUE-st.G(g,3))^2));
  extra=(21/log(10))*motionSpread./distance;b.levelStd(g,:)=hypot(b.levelStd(g,:),extra);
 end
end
[z1,z2]=worldNormals(N,ng,c.sampleSeed);snr=zeros(N,ng,nt);
for k=1:nt
 rho=exp(-times(k)/max(.1,c.residualTimeScale));
 snr(:,:,k)=b.mean(:,k).'+b.levelStd(:,k).'.*(rho*z1+sqrt(1-rho^2)*z2);
end
success=innovation_link_success(snr,b.fadingStd,p,bank);
scoreProbability=success;
if c.windowRiskPlanning
 z=innovation_fast_worlds(N,ng,nt,c.sampleSeed);
 realized=snr+reshape(b.fadingStd,[1 ng nt]).*z;
 riskSuccess=innovation_link_success(realized,zeros(ng,nt),p,bank);
 scoreProbability=cat(1,success,riskSuccess);
end
grid=innovation_planning_grid(st,cfg,p,bank);capacity=grid.capacityBps;
actions=struct('kind','incumbent','target',0,'delay',0);
referencePath=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),cfg);
distance=sqrt(sum((st.G-[positions(:,end);cfg.hUE].').^2,2));[~,order]=sort(distance);
candidates=order(order~=st.serving);candidates=candidates(1:min(c.maxCandidates,numel(candidates)));
if st.distanceCandidate>0
 candidates=unique([st.distanceCandidate;candidates(:)],'stable');
 if ~isfield(st,'retentionHealthy') || st.retentionHealthy
  actions(end+1)=struct('kind','defer','target',st.distanceCandidate,'delay',0);
 end
end
recoveryTarget=0;recoveryMode=c.qualityRecovery && isfield(st,'retentionHealthy') && ~st.retentionHealthy;
if c.qualityRecovery && isfield(st,'retentionHealthy') && ~st.retentionHealthy && ~isempty(referencePath.events) && referencePath.events(1,1)<=c.reportHorizon
 recoveryTarget=referencePath.events(1,5);candidates=unique([candidates(:);recoveryTarget],'stable');
end
if recoveryMode && referencePath.terminalServing~=st.serving
 candidates=unique([candidates(:);referencePath.terminalServing],'stable');
end
if c.strictCandidateCount>0 && numel(candidates)>c.strictCandidateCount
 % Bound urgent computation without truncating the protection horizon.
 % Ranking uses only the already-constructed public predictive model.
 eligible=true(size(candidates));
 if isfield(st,'returnProtectionUntil')
  latestFresh=st.time+c.computeDelay+c.probeDelay+c.reportDecisionDelay+c.probeMaxAge;
  eligible=st.returnProtectionUntil(candidates)<=latestFresh;
 end
 pool=candidates(eligible);
 if ~isempty(pool)
  quality=reshape(mean(success(:,pool,:,1),[1 3]),[],1);[~,rank]=sort(quality,'descend');
  candidates=pool(rank(1:min(c.strictCandidateCount,numel(rank))));
 else,candidates=candidates(1:min(c.strictCandidateCount,numel(candidates)));end
end
for site=candidates(:).'
 for delay=innovation_action_delays(st,cfg,c.computeDelay)
  if st.time+delay+dispatch-belief.time(site)<=c.probeMaxAge
   actions(end+1)=struct('kind','switch','target',site,'delay',delay); %#ok<AGROW>
  end
 end
end
if st.distanceCandidate>0
 basePath=referencePath;
 if ~isempty(basePath.events) && basePath.events(1,1)>=c.computeDelay
  for delay=c.timingDelays(2:end)
   executionDelay=basePath.events(1,1)+delay;
   if st.time+executionDelay+dispatch-belief.time(st.distanceCandidate)<=c.probeMaxAge
    actions(end+1)=struct('kind','switch','target',st.distanceCandidate,'delay',executionDelay); %#ok<AGROW>
   end
  end
 end
end
if c.modelDispatchGate
 direct=innovation_dispatch_value_cache(st,belief,actions,cfg,p,bank,st.time,NaN,0,belief.time(st.serving));
 executable=innovation_dispatch_value_mask(direct,belief.lastSNR(st.serving),NaN);
 actions=actions(executable);
end
values=zeros(N,numel(actions));outages=values;payloads=values;paths=cell(1,numel(actions));
for k=1:numel(actions)
 paths{k}=rollout_dist_reference(st,actions(k),cfg);
 [values(:,k),outages(:,k),payloads(:,k)]=score(paths{k},grid,scoreProbability,cfg,zeros(0,2));
end
if isequal(referencePath.segments,paths{1}.segments)
 base=values(:,1);baseOut=outages(:,1);basePayload=payloads(:,1);
else
 [base,baseOut,basePayload]=score(referencePath,grid,scoreProbability,cfg,zeros(0,2));
end
incumbent=values(:,1);incumbentOut=outages(:,1);
continuation=incumbent;continuationOut=incumbentOut;continuationPayload=payloads(:,1);
continuationKind='raw-incumbent';
if c.continuationEnvelope && c.enableQueries
 % Root admission uses a conservative comparator. The actual controller can
 % reject a poor distance target without buying this OPTIONAL measurement.
 % A per-model-world upper envelope of raw continuation and staying prevents
 % credit for that free retention. This is a deliberately optimistic bound
 % on the comparator, NOT a clairvoyant proposed policy or exact protocol
 % simulation. Delivered-report action selection retains its original model.
 stay=struct('segments',[0 H st.serving]);
 [stayValue,stayOut,stayPayload]=score(stay,grid,scoreProbability,cfg,zeros(0,2));
 useStay=stayValue>continuation;
 continuation(useStay)=stayValue(useStay);continuationOut(useStay)=stayOut(useStay);
 continuationPayload(useStay)=stayPayload(useStay);continuationKind='conservative-raw-or-stay-envelope';
end
penalty=zeros(1,numel(actions));
for k=2:numel(actions)
 different=paths{k}.terminalServing~=referencePath.terminalServing || paths{k}.terminalProtocol~=referencePath.terminalProtocol || ...
  paths{k}.terminalServing~=paths{1}.terminalServing || paths{k}.terminalProtocol~=paths{1}.terminalProtocol;
 penalty(k)=different*capacity*c.terminalSeconds;
end
delta=values-base;improvement=values-continuation;
gainDIST=mean(delta,1)-c.confidenceZ*std(delta,0,1)/sqrt(N)-penalty;
gainIncumbent=mean(improvement,1)-c.confidenceZ*std(improvement,0,1)/sqrt(N)-penalty;
gain=min(gainDIST,gainIncumbent);
risk=mean(outages-baseOut,1)+c.confidenceZ*std(outages-baseOut,0,1)/sqrt(N);
riskIncumbent=mean(outages-continuationOut,1)+c.confidenceZ*std(outages-continuationOut,0,1)/sqrt(N);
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
 'predictedGainBits',mean(payloads(:,bestIndex)-basePayload),'gainLowerBits',gain(bestIndex), ...
 'gainVsDISTLowerBits',gainDIST(bestIndex),'gainVsIncumbentLowerBits',gainIncumbent(bestIndex), ...
 'outageDifferenceUpperSeconds',risk(bestIndex),'netInformationValueBits',0, ...
 'probeStart',inf,'probeFinish',inf,'probeDelivery',inf,'reason','baseline', ...
 'baselineExpectedBits',mean(basePayload),'chosenExpectedBits',mean(payloads(:,bestIndex)), ...
 'baselineUtilityBits',mean(base),'chosenUtilityBits',mean(values(:,bestIndex)), ...
 'windowRiskPlanning',c.windowRiskPlanning,'continuationBenchmark',continuationKind, ...
 'continuationExpectedPayloadBits',mean(continuationPayload),'continuationExpectedUtilityBits',mean(continuation), ...
 'predictedPayloadVsContinuationBits',mean(payloads(:,bestIndex)-continuationPayload), ...
 'terminalPenaltyBits',penalty(bestIndex),'candidateCount',numel(candidates),'worlds',N,'validUntil',st.time+H, ...
 'riskTailFraction',c.riskTailFraction,'recoveryQuery',false,'recoveryQueryGainBits',0,'recoveryTerminalPenaltyBits',0, ...
 'reportEdges',[-inf 8 9.5 11 14 inf],'servingReportEdges',[-inf 8 11 14 inf], ...
 'branchKind',{{}},'branchTarget',[],'branchDelay',[],'reportCache',struct([]), ...
 'expectedRecoveryFraction',0,'evaluationHorizonSeconds',H,'predictedPayloadVsIncumbentBits',mean(payloads(:,bestIndex)-payloads(:,1)));
if bestIndex>1,plan.reason='paired-net-payload';else,plan.kind='baseline';end
if ~c.enableQueries,return;end
budget=c.probeBudgetFraction*innovation_capacity(cfg,p,bank,st.time)-st.spentProbeBits;
if st.pendingProbe || st.time<c.decisionWarmup,return;end
% Compare immediate measurement with a confirmation close to the incumbent's
% next predicted handover; no future channel or future budget is accessed.
requests=st.time+c.computeDelay;
if ~isempty(paths{1}.events)
 eventTime=paths{1}.events(1,1);
 near=st.time+max(c.computeDelay,eventTime-c.probeDelay-c.probeDuration-c.reportDecisionDelay-c.probeLeadSeconds);
 if near>requests+.005,requests(end+1)=near;end
end
if strcmp(c.queryPolicy,'fixed'),requests=requests(end);end
if c.onlyImmediateQueries,requests=requests(1);end
recoveryAccepted=false;bestRecoveryGain=0;recoveryMode=recoveryMode && ~strcmp(plan.kind,'switch');
for requested=requests
 [pa,pb,cost]=innovation_probe_slot(requested,cfg,p,bank);
 if ~isfinite(pa) || cost>budget+1e-6,continue;end
 [~,delivery]=innovation_next_ul(pb+c.probeDelay,cfg);wait=delivery-st.time+c.reportDecisionDelay;if wait>=H,continue;end
 if c.scopeConsistent && delivery-st.time+c.reportHorizon>H+1e-10,continue;end
 after=struct('kind','resume','target',0,'delay',wait,'activationDelay',pa-st.time,'endDelay',H);
 if st.distanceCandidate>0,after(end+1)=struct('kind','probe_defer','target',st.distanceCandidate,'delay',wait,'activationDelay',pa-st.time,'endDelay',H);end
 for site=candidates(:).'
  for delay=innovation_action_delays(st,cfg,wait)
   after(end+1)=struct('kind','switch','target',site,'delay',delay,'activationDelay',pa-st.time,'endDelay',H); %#ok<AGROW>
  end
 end
 holdIndex=0;briefSeconds=min(c.evidenceHoldSeconds,max(0,c.probeMaxAge-(delivery-pb)-c.reportDecisionDelay));
 if st.distanceCandidate>0 && briefSeconds>0
  after(end+1)=struct('kind','brief_defer','target',st.distanceCandidate,'delay',wait,'activationDelay',pa-st.time,'endDelay',wait+briefSeconds);
  holdIndex=numel(after);
 end
 for aa=1:numel(after),after(aa).protectionEnd=H;end
 if c.reportProtectionTiming
  protection=min(H,delivery-st.time+c.reportHorizon);
  for aa=1:numel(after)
   after(aa).protectionEnd=protection;
   if strcmp(after(aa).kind,'probe_defer'),after(aa).endDelay=protection;end
  end
 end
 recoveryIndex=zeros(ng,1);
 if c.closedLoopValue && recoveryMode
  for ss=candidates(:).'
   aa=after(1);aa.kind='recovery_switch';aa.target=ss;aa.delay=wait;
   aa.protectionEnd=wait-c.reportDecisionDelay+c.qualityWindow;
   after(end+1)=aa;recoveryIndex(ss)=numel(after); %#ok<AGROW>
  end
 end
 postValues=zeros(N,numel(after));postOut=postValues;postPayload=postValues;postPenalty=zeros(1,numel(after));
 for k=1:numel(after)
  path=rollout_dist_reference(st,after(k),cfg);
  [postValues(:,k),postOut(:,k),postPayload(:,k)]=score(path,grid,scoreProbability,cfg,[pa pb]-st.time);
  different=path.terminalServing~=referencePath.terminalServing || path.terminalProtocol~=referencePath.terminalProtocol || ...
   path.terminalServing~=paths{1}.terminalServing || path.terminalProtocol~=paths{1}.terminalProtocol;
  postPenalty(k)=different*capacity*c.terminalSeconds;
 end
 kProbe=min(nt,max(1,round((pb-st.time)/cfg.dT)+1));kServing=min(nt,max(1,round(wait/cfg.dT)+1));
 if c.windowRiskPlanning
  block=floor((st.time+1e-10)/cfg.dT);
  kProbe=min(nt,max(1,floor((pb+1e-10)/cfg.dT)-block+1));
  kServing=min(nt,max(1,floor((st.time+wait+1e-10)/cfg.dT)-block+1));
 end
 servingAcquisition=st.time+wait;
 if c.reportAcquisitionClock
  servingAcquisition=innovation_serving_report_clock(delivery,cfg);
  if ~isfinite(servingAcquisition),continue;end
  if c.windowRiskPlanning
   kServing=min(nt,max(1,floor((servingAcquisition+1e-10)/cfg.dT)-floor((st.time+1e-10)/cfg.dT)+1));
  else,kServing=min(nt,max(1,round((servingAcquisition-st.time)/cfg.dT)+1));end
 end
 currentLatent=snr(:,st.serving,kServing);currentNoise=sqrt(c.servingNoiseStd^2+b.fadingStd(st.serving,kServing)^2);
 for site=candidates(:).'
  if st.time-st.lastProbe(site)<c.probeCooldown,continue;end
  if strcmp(c.queryPolicy,'fixed') && (site~=st.distanceCandidate || st.time+wait-belief.time(site)<=c.probeMaxAge),continue;end
  latent=snr(:,site,kProbe);sd=sqrt(c.probeNoiseStd^2+b.fadingStd(site,kProbe)^2);
  allowed=true(1,numel(after));if holdIndex>0,allowed(holdIndex)=false;end
  allowed(recoveryIndex(recoveryIndex>0))=false;
  for a=1:numel(after)
   if strcmp(after(a).kind,'switch')
    target=after(a).target;allowed(a)=((target==site && st.time+after(a).delay+dispatch-pb<=c.probeMaxAge) || st.time+after(a).delay+dispatch-belief.time(target)<=c.probeMaxAge);
   end
  end
  cache=struct('currentLatent',currentLatent,'currentNoise',currentNoise,'neighbourLatent',latent,'neighbourNoise',sd, ...
   'values',postValues,'outages',postOut,'penalty',postPenalty,'allowed',allowed, ...
   'base',base,'baseOut',baseOut,'incumbentOut',incumbentOut,'actions',after,'decisionTime',st.time);
  if c.modelDispatchGate
   cache.dispatch=innovation_dispatch_value_cache(st,belief,after,cfg,p,bank,delivery,pb,site,servingAcquisition);
  end
  if site==st.distanceCandidate && holdIndex>0
   cache.fallback=innovation_fallback_cache(cfg,p,bank,b.fadingStd(st.serving,kServing),b.fadingStd(site,kProbe),holdIndex);
  end
  if recoveryIndex(site)>0
   currentVariance=belief.variance(st.serving);R=c.servingNoiseStd^2+c.quantizationDB^2/12+b.fadingStd(st.serving,kServing)^2;
   count=max(0,round((servingAcquisition-belief.time(st.serving))/c.servingPeriod));
   for rr=1:count
    prior=currentVariance+c.levelProcessDBPerSqrtSecond^2*c.servingPeriod;
    currentVariance=max(c.measurementVarianceFloor,prior*R/(prior+R));
   end
   targetVariance=c.probeNoiseStd^2+c.quantizationDB^2/12+b.fadingStd(site,kProbe)^2;
   cache.recovery=innovation_recovery_response_cache(delivery,cfg,p,bank,currentVariance,targetVariance, ...
    b.fadingStd(st.serving,kServing),b.fadingStd(site,kProbe),recoveryIndex(site));
  end
  cache=innovation_prepare_cache(cache);
  % Four tensor-product two-point Gaussian quadrature observations per
  % latent world. The SAME continuous posterior selector runs at delivery.
  obsCurrent=currentLatent+currentNoise*[-1 -1 1 1];
  obsNeighbour=latent+sd*[-1 1 -1 1];
  if c.closedLoopValue
   obsCurrent=c.quantizationDB*round(obsCurrent/c.quantizationDB);obsNeighbour=c.quantizationDB*round(obsNeighbour/c.quantizationDB);
  end
  [chosen,observationDiagnostic]=innovation_report_choice(cache,obsCurrent(:),obsNeighbour(:),cfg);
  recoveryFraction=mean(observationDiagnostic.recoveryChoice);
  index=sub2ind(size(postValues),repmat((1:N)',4,1),chosen);
  value=mean(reshape(postValues(index),N,4),2);out=mean(reshape(postOut(index),N,4),2);
  terminal=mean(postPenalty(chosen));
  d=value-base;di=value-continuation;
  lowerDIST=mean(d)-c.confidenceZ*std(d)/sqrt(N)-terminal;
  lowerIncumbent=mean(di)-c.confidenceZ*std(di)/sqrt(N)-terminal;lower=min(lowerDIST,lowerIncumbent);
  upper=mean(out-baseOut)+c.confidenceZ*std(out-baseOut)/sqrt(N);
  upperIncumbent=mean(out-continuationOut)+c.confidenceZ*std(out-continuationOut)/sqrt(N);
  evsi=mean(value)-terminal-max([mean(continuation) mean(values(:,safe),1)-penalty(safe)]);
  recoveryGain=0;recoveryPenalty=0;recovery=false;
  if ~c.closedLoopValue && recoveryMode && requested==requests(1) && wait+c.qualityWindow<=H
   % A guarded continuation cannot obtain a new cell's quality for free.
   % Charge the existing terminal reserve for a transient recovery cell:
   % a short recovery window must not hide the next required handover.
   command=wait+cfg.T_prepISAC;finish=command+c.handoverInterruptionPrior;
   interval=grid.start>=wait-1e-10 & grid.finish<=wait+c.qualityWindow+1e-10;
   recoveryBefore=grid.finish<=command+1e-10;recoveryAfter=grid.start>=finish-1e-10;net=zeros(N,1);
   timeBin=min(nt,max(1,round(finish/cfg.dT)+1));
   if c.windowRiskPlanning,timeBin=min(nt,max(1,floor((st.time+finish+1e-10)/cfg.dT)-floor((st.time+1e-10)/cfg.dT)+1));end
   for kind=1:3
    net=net+sum(grid.tbs(interval & recoveryAfter & grid.kind==kind))*success(:,site,timeBin,kind)- ...
     sum(grid.tbs(interval & ~recoveryBefore & grid.kind==kind))*success(:,st.serving,timeBin,kind);
   end
   recoveryPenalty=(site~=referencePath.terminalServing)*capacity*c.terminalSeconds;
   recoveryGain=mean(max(0,net))-cost-recoveryPenalty;recovery=recoveryGain>max(c.minimumGainBits,bestRecoveryGain);
  end
  if recovery || (~recoveryAccepted && (strcmp(c.queryPolicy,'fixed') || (lower>best+c.minimumGainBits && upper<=1e-10 && upperIncumbent<=1e-10 && evsi>0)))
   best=lower;plan.kind='probe';plan.target=site;plan.delay=0;
   plan.predictedGainBits=mean(reshape(postPayload(index),N,4)-basePayload,'all');plan.gainLowerBits=lower;plan.outageDifferenceUpperSeconds=upper;
   plan.gainVsDISTLowerBits=lowerDIST;plan.gainVsIncumbentLowerBits=lowerIncumbent;
   plan.netInformationValueBits=evsi;plan.probeStart=pa;plan.probeFinish=pb;plan.probeDelivery=delivery;
   plan.reason='continuous-joint-report-value';plan.chosenExpectedBits=mean(postPayload(index));plan.chosenUtilityBits=mean(value);plan.terminalPenaltyBits=terminal;
   plan.predictedPayloadVsIncumbentBits=mean(reshape(postPayload(index),N,4)-payloads(:,1),'all');
   plan.predictedPayloadVsContinuationBits=mean(reshape(postPayload(index),N,4)-continuationPayload,'all');
   plan.reportCache=cache;plan.recoveryQuery=recovery;plan.recoveryQueryGainBits=recoveryGain;plan.recoveryTerminalPenaltyBits=recoveryPenalty;
   if recovery,recoveryAccepted=true;bestRecoveryGain=recoveryGain;plan.reason='poor-source-preconfirmation';end
   if c.closedLoopValue
    plan.expectedRecoveryFraction=recoveryFraction;plan.recoveryQuery=recoveryFraction>0;
    plan.recoveryQueryGainBits=plan.predictedGainBits;plan.reason='observable-report-policy-value';
   end
  end
 end
end
end

function [value,outage,payload]=score(path,g,prob,cfg,gaps)
[total,allOut]=innovation_score_path(path,g,prob,cfg,gaps);
if cfg.innovation.windowRiskPlanning
 N=cfg.innovation.worlds;payload=total(1:N);outage=allOut(N+1:end);
 % One lost service second is priced at one capacity-second. The original
 % hard empirical acceptance thresholds remain separate and unchanged.
 value=payload-g.capacityBps*outage;
else
 payload=total;value=total;outage=allOut;
end
end
function y=normalCDF(x),y=.5*erfc(-x/sqrt(2));end
function [a,b]=worldNormals(n,g,seed)
persistent cacheA cacheB cacheKey
key=[n g seed];if isempty(cacheKey) || ~isequal(key,cacheKey)
 r=RandStream('mt19937ar','Seed',seed);cacheA=randn(r,n,g);cacheB=randn(r,n,g);cacheKey=key;
end
a=cacheA;b=cacheB;
end
