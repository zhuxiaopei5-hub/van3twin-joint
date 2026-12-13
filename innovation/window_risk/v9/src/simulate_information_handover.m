function res=simulate_information_handover(geo,sc,cfg,phy,p,bank,mode,seed)
% Baseline-identical polar tracking/beam, with separate public planning data.
assert(ismember(mode,{'OFF','VALUE','FIXED_PROBE','NO_EVIDENCE','NO_QUERY_VALUE'}));active=~strcmp(mode,'OFF');
if strcmp(mode,'NO_EVIDENCE'),cfg.innovation.evidenceFallback=false;end
if strcmp(mode,'NO_QUERY_VALUE'),cfg.innovation.queryPolicy='fixed';end
tol=1e-10;G=sc.gNB;ng=sc.nG;Ni=geo.Ni;T=cfg.dT;nb=geo.nb;
times=reshape(geo.measOffsets(:)+(0:nb-1)*T,1,[]);q=1;t=0;
[~,s]=max(geo.rsrp_cb(:,1));state=0;target=0;command=inf;finish=inf;
lastHO=-inf;previous=0;pp=0;events=zeros(0,5);interruptions=zeros(0,2);segments=zeros(0,8);
kf=[];trackTime=NaN;trackCell=0;estPos=[];estTime=NaN;dtc=zeros(ng,1);motion=innovation_motion('init');
broker=observation_broker('init',ng,cfg);belief=predict_link_belief('init',ng,cfg);
stream=RandStream('mt19937ar','Seed',mod(seed+190700001,2^32-1));noise=randn(stream,ng,nb,2);drops=rand(stream,ng,nb,2);
nextServing=cfg.innovation.servingPhase;holdUntil=-inf;veto=zeros(ng,1)-inf;returnProtection=zeros(ng,1)-inf;
plannedTime=inf;plannedCell=0;plannedProtection=-inf;lastPlan=-inf;plans=struct([]);plannerTimes=[];
plannedOrigin='';eventLog=struct([]);
pendingTime=inf;pendingPlan=struct([]);pendingSource=0;pendingOrigin=0;pendingCandidate=0;
queryId=0;querySource=0;queryPlan=struct([]);
scheduledTime=inf;scheduledSource=0;scheduledPlan=struct([]);scheduledCancelled=0;probeDecisions=struct([]);
health=innovation_health_monitor('init');recoveries=struct([]);
latestSNR=nan(ng,1);latestTime=-inf(ng,1);cacheSNR=NaN;cacheLoS=false;
observed=0;skipped=0;acquisitionErrors=0;deadlineMisses=0;
while t<geo.T-tol
 physical=false;decisionOrigin='DIST';
 if state==1 && t>=command-tol,state=2;physical=true;end
 if state==2 && t>=finish-tol
  if target==previous && finish-lastHO<1.5,pp=pp+1;end
  previous=s;s=target;lastHO=finish;state=0;command=inf;finish=inf;dtc(:)=0;physical=true;
 end
 [broker,messages]=observation_broker('poll',broker,t,cfg);
 if ~isempty(messages)
  belief=predict_link_belief('update',belief,messages,t,G,sc.gNBpsi,cfg);
  for j=1:numel(messages)
   a=messages(j);if a.valid && a.acquiredTime>latestTime(a.cell),latestSNR(a.cell)=a.snr;latestTime(a.cell)=a.acquiredTime;end
   health=innovation_health_monitor('observe',health,a,s,cfg,p,bank);
  end
  if ismember(mode,{'VALUE','NO_EVIDENCE','NO_QUERY_VALUE'}) && health.cell==s && health.poor && state==0
   invalid=find(veto>t+tol & veto>returnProtection+tol);
   if ~isempty(invalid)
    entry=struct('time',t,'serving',s,'fraction',health.fraction,'revokedTargets',invalid);
    if isempty(recoveries),recoveries=entry;else,recoveries(end+1)=entry;end %#ok<AGROW>
    veto(invalid)=returnProtection(invalid);pendingTime=inf;pendingPlan=struct([]);scheduledTime=inf;scheduledPlan=struct([]);
   end
  end
  for j=1:numel(messages)
   a=messages(j);
   if a.id==queryId
    if a.valid && querySource==s && state==0 && ~isempty(queryPlan.reportCache) && t-latestTime(s)<=cfg.innovation.servingMaxAge
     guard=tic;[choice,posterior]=innovation_report_choice(queryPlan.reportCache,latestSNR(s),a.snr,cfg);guardSeconds=toc(guard);
     if cfg.innovation.enforceRuntimeDeadline && guardSeconds>cfg.innovation.reportDecisionDelay,choice=1;end
     action=queryPlan.reportCache.actions(choice);branch=action.kind;targetCell=action.target;
     qlog=struct('time',t,'source',s,'measuredCell',a.cell,'servingSNR',latestSNR(s),'neighbourSNR',a.snr,'branch',branch,'target',targetCell, ...
      'effectiveWorlds',posterior.effectiveWorlds,'supportSquared',posterior.supportSquared,'guardSeconds',guardSeconds, ...
      'posteriorFallback',posterior.fallback,'evidenceHold',posterior.evidenceHold,'deadlineMiss',guardSeconds>cfg.innovation.reportDecisionDelay);
     if isempty(probeDecisions),probeDecisions=qlog;else,probeDecisions(end+1)=qlog;end %#ok<AGROW>
     switch branch
      case 'probe_defer'
       if ~(health.cell==s && health.poor),veto(targetCell)=max(veto(targetCell),queryPlan.validUntil);end
      case 'brief_defer'
       expiry=min(queryPlan.validUntil,t+cfg.innovation.reportDecisionDelay+action.endDelay-action.delay);
       veto(targetCell)=max(veto(targetCell),expiry);
      case 'switch',plannedTime=t+cfg.innovation.reportDecisionDelay;plannedCell=targetCell;plannedProtection=queryPlan.validUntil;plannedOrigin='probe-tree';
      case 'resume' % Continue the incumbent policy, including live deferrals.
     end
    end
    queryId=0;querySource=0;queryPlan=struct([]);holdUntil=t+cfg.innovation.reportDecisionDelay;
   end
  end
 end
 if isfinite(scheduledTime)
  cancel=scheduledSource~=s || state~=0;
  if ~cancel && t-latestTime(s)<=cfg.innovation.servingMaxAge && latestSNR(s)<8 && scheduledTime-t>cfg.innovation.probeLeadSeconds
   level=belief.mean(s)+innovation_nominal_snr(belief.position(:,s),G(s,:),sc.gNBpsi(s),cfg);
   cancel=level<11;
  end
  if cancel,scheduledTime=inf;scheduledPlan=struct([]);scheduledCancelled=scheduledCancelled+1;end
 end
 isObs=q<=numel(times) && abs(t-times(q))<tol;releasingHold=abs(t-holdUntil)<tol;candidate=0;
 inProbe=any(broker.gaps(:,1)<=t+tol & broker.gaps(:,2)>t+tol);
 if isObs
  physical=true;l=floor((q-1)/Ni)+1;i=mod(q-1,Ni)+1;
  if state~=2 && ~inProbe
   [z,R]=radar_observation(geo,l,i,G(s,:),cfg);observed=observed+1;
   elapsed=0;if ~isnan(trackTime),elapsed=t-trackTime;end
   step=cfg;step.dT=elapsed;
   if isempty(kf) || trackCell~=s,kf=kf_polar('init',z,cfg);kf.P=R;x=z;
   else,o=kf_polar('step',kf,z,R,step);kf=o{1};x=o{2};end
   xyz=G(s,:)'+x(3)*[cos(x(2))*cos(x(1));cos(x(2))*sin(x(1));sin(x(2))];
   kf.origin=G(s,:)';estPos=xyz(1:2);estTime=t;trackTime=t;trackCell=s;
   motion=innovation_motion('observe',motion,z,G(s,:),t,cfg);
   if state==0 && t-lastHO>=cfg.handover.minInterval
    d=sqrt(sum((G-[estPos;cfg.hUE].').^2,2));condition=d+cfg.dOffset<d(s);condition(s)=false;
    dtc(condition)=dtc(condition)+1;dtc(~condition)=0;
   end
  elseif inProbe,skipped=skipped+1;end
  q=q+1;
 end
 % Extra measurement/report events must not create extra beam refreshes.
 % This preserves the frozen PHY approximation under harmless segmentation.
 if abs(t/T-round(t/T))<1e-8,physical=true;end
 if physical && state~=2
  [cacheSNR,~]=innovation_world_snr(geo,sc,cfg,s,t,kf,estPos,estTime);
  l=min(nb,floor((t+tol)/T)+1);cacheLoS=geo.los(s,l);
 end
 if abs(t-nextServing)<tol
  if state~=2 && ~inProbe && ~isempty(estPos)
   [broker,~]=observation_broker('request_serving',broker,s,t,cfg);
  end
  nextServing=nextServing+cfg.innovation.servingPeriod;
 end
 due=observation_broker('due_acquisition',broker,t);
 for j=1:numel(due)
  a=due(j);valid=state~=2 && (~strcmp(a.type,'neighbour') || a.source==s);
  pos=estPos;value=NaN;kind=1;if strcmp(a.type,'neighbour'),kind=2;end
  if valid
   if kind==1,value=cacheSNR;[~,pos]=innovation_world_snr(geo,sc,cfg,s,t,kf,estPos,estTime);
   else,[value,pos]=innovation_world_snr(geo,sc,cfg,a.cell,t,kf,estPos,estTime);end
  else,acquisitionErrors=acquisitionErrors+1;end
  l=min(nb,floor((t+tol)/T)+1);prob=cfg.innovation.servingDropProbability;
  if kind==2,prob=cfg.innovation.probeDropProbability;end
  broker=observation_broker('acquire',broker,a.id,t,value,noise(a.cell,l,kind),drops(a.cell,l,kind)<prob,pos,cfg);
 end
 if pendingTime<=t+tol
  if state==0 && s==pendingSource && ~isfinite(plannedTime)
   plan=pendingPlan;
   switch plan.kind
    case 'probe'
     scheduledTime=max(t,plan.probeStart);scheduledSource=s;scheduledPlan=plan;
    case 'defer'
     if ~(health.cell==s && health.poor),veto(plan.target)=max(veto(plan.target),plan.validUntil);end
    case 'switch',plannedTime=max(t,pendingOrigin+plan.delay);plannedCell=plan.target;plannedProtection=plan.validUntil;plannedOrigin='direct-plan';
    case 'baseline'
     % A no-op must not erase an earlier, still-valid deferred handover.
     % A later positive switch decision can override it explicitly.
   end
  end
  pendingTime=inf;pendingPlan=struct([]);
 end
 if scheduledTime<=t+tol
  plan=scheduledPlan;
  if state==0 && s==scheduledSource
   [broker,ok,r,~]=observation_broker('request_neighbour',broker,s,plan.target,t,estPos,cfg,p,bank);
   if ok,holdUntil=r.deliveryTime;queryId=r.id;querySource=s;queryPlan=plan;end
  end
  scheduledTime=inf;scheduledPlan=struct([]);
 end
 if state==0 && plannedTime<=t+tol
  decisionOrigin=plannedOrigin;
  candidate=plannedCell;plannedTime=inf;plannedCell=0;
  if t-latestTime(candidate)>cfg.innovation.probeMaxAge+tol,candidate=0;end
  if candidate>0 && candidate~=s
   veto(s)=max(veto(s),plannedProtection);returnProtection(s)=max(returnProtection(s),plannedProtection);
  end
  plannedProtection=-inf;
 elseif state==0 && ~inProbe && isempty(estPos)==false && t>=holdUntil-tol && ~isfinite(plannedTime)
  possible=find(dtc>=max(1,cfg.innovation.K));possible(possible==s)=[];
  rawCandidate=0;if ~isempty(possible),rawCandidate=possible(1);end
  eligible=possible(veto(possible)<=t+tol);
  if ~isempty(eligible),candidate=eligible(1);end
  if ~active
   if ~isObs,candidate=0;end
  elseif strcmp(mode,'FIXED_PROBE')
   if candidate>0
    fresh=t-latestTime(candidate)<=cfg.innovation.probeMaxAge;
    if ~fresh
     [broker,ok,r,~]=observation_broker('request_neighbour',broker,s,candidate,t,estPos,cfg,p,bank);
     if ok,holdUntil=r.deliveryTime;candidate=0;end
    else
     cur=latestSNR(s);val=latestSNR(candidate);
     ready=(cur<10.5 && (val>cur+1 || val>=10)) || (cur>=10.5 && val>=11.5 && val>=cur-6);
     if ~ready,candidate=0;end
    end
   end
  else
   currentPoor=isfinite(latestSNR(s)) && t-latestTime(s)<=cfg.innovation.servingMaxAge && latestSNR(s)<11;
   early=find(dtc>=max(1,cfg.innovation.K-8));early(early==s)=[];
   planningCandidate=rawCandidate;if planningCandidate==0 && ~isempty(early),planningCandidate=early(1);end
   if planningCandidate==0 && motion.ready
    forecast=estPos+motion.velocity*min(cfg.innovation.computeDelay+.20,cfg.innovation.horizon/2);
    dd=sqrt(sum((G-[forecast;cfg.hUE].').^2,2));future=find(dd+cfg.dOffset<dd(s));future(future==s)=[];
    if ~isempty(future),planningCandidate=future(1);end
   end
   shouldPlan=(planningCandidate>0 || currentPoor) && t-lastPlan>=cfg.innovation.plannerPeriod-tol && motion.ready && ~isfinite(pendingTime) && ~isfinite(scheduledTime);
   if shouldPlan
    velocity=motion.velocity;
    pending=~isempty(broker.queue) && any(strcmp({broker.queue.type},'neighbour') & ~[broker.queue.delivered]);
    st=struct('time',t,'serving',s,'position',estPos,'velocity',velocity,'dtc',dtc,'K',cfg.innovation.K, ...
     'G',G,'psi',sc.gNBpsi,'distanceCandidate',planningCandidate,'spentProbeBits',broker.spentProbeBits, ...
     'pendingProbe',pending,'lastProbe',broker.lastProbe,'vetoUntil',veto,'retentionHealthy',~(health.cell==s && health.poor));
    timer=tic;plan=plan_information_handover(st,belief,cfg,p,bank);elapsed=toc(timer);plannerTimes(end+1)=elapsed;lastPlan=t;
    log=plan;log.time=t;log.source=s;log.distanceCandidate=planningCandidate;log.maxMessageAcquisition=max(belief.time);
    log.maxMessageDelivery=max(belief.delivery);log.elapsedSeconds=elapsed;log.applyTime=t+cfg.innovation.computeDelay;
    log.publicState=st;log.beliefAtDecision=belief;log.vetoAtDecision=veto;
    if isempty(plans),plans=log;else,plans(end+1)=log;end %#ok<AGROW>
    if elapsed<=cfg.innovation.computeDelay || ~cfg.innovation.enforceRuntimeDeadline
     pendingTime=t+cfg.innovation.computeDelay;pendingPlan=plan;pendingSource=s;pendingOrigin=t;pendingCandidate=planningCandidate;
    else,deadlineMisses=deadlineMisses+1;end
   elseif rawCandidate>0 && veto(rawCandidate)>t+tol,candidate=0;
   elseif ~isObs && isempty(messages) && ~releasingHold,candidate=0;end
  end
 end
 if candidate>0 && candidate~=s && state==0
  detail=struct('time',t,'source',s,'target',candidate,'origin',decisionOrigin,'position',estPos, ...
   'velocity',motion.velocity,'motionReady',motion.ready,'dtc',dtc,'vetoUntil',veto, ...
   'lastSNR',latestSNR,'lastAcquisition',latestTime,'pendingTime',pendingTime,'queryId',queryId);
  if isempty(eventLog),eventLog=detail;else,eventLog(end+1)=detail;end %#ok<AGROW>
  k=size(events,1)+1;duration=geo.TintIsac(mod(k-1,numel(geo.TintIsac))+1);
  target=candidate;command=t+cfg.T_prepISAC;finish=command+duration;state=1;
  events(end+1,:)=[t command finish s target]; %#ok<AGROW>
  if command<geo.T,interruptions(end+1,:)=[command min(finish,geo.T)];end %#ok<AGROW>
 end
 nextObs=inf;if q<=numel(times),nextObs=times(q);end
 nextProtocol=inf;if state==1,nextProtocol=command;elseif state==2,nextProtocol=finish;end
 nextBroker=observation_broker('next',broker,t);
 nextBlock=(floor((t+tol)/T)+1)*T;
 nextRelease=inf;if holdUntil>t+tol,nextRelease=holdUntil;end
 nextVeto=inf;expiry=veto(veto>t+tol);if ~isempty(expiry),nextVeto=min(expiry);end
 next=min([nextVeto nextObs nextProtocol nextBroker nextServing plannedTime pendingTime scheduledTime nextRelease nextBlock geo.T]);
 assert(next>t+tol/10,'lbs:InformationClock','Simulation clock stalled');
 if state==2,snr=NaN;los=false;ber=NaN;bler=NaN;serv=0;
 else,snr=cacheSNR;los=cacheLoS;v=min(max(snr,phy.snr_dB(1)),phy.snr_dB(end));
  ber=interp1(phy.snr_dB,phy.ber,v,'linear');bler=interp1(phy.snr_dB,phy.bler,v,'linear');serv=s;end
 segments(end+1,:)=[t next serv snr los ber bler double(serv>0)]; %#ok<AGROW>
 t=next;
end
[metric,windows]=innovation_metrics(segments,broker.gaps,cfg,p,bank);
done=events(:,3)<=geo.T+tol;
res=struct('method',mode,'nHO',sum(done),'pingpong',pp,'events',events,'interruptionIntervals',interruptions, ...
 'segments',segments,'metrics',metric,'windows',windows,'broker',broker,'plans',plans, ...
 'eventLog',eventLog, ...
 'probeDecisions',probeDecisions,'scheduledProbeCancellations',scheduledCancelled, ...
 'recoveries',recoveries, ...
 'observedRadarSamples',observed,'skippedRadarSamples',skipped,'invalidAcquisitions',acquisitionErrors, ...
 'plannerCalls',numel(plannerTimes),'plannerSeconds',sum(plannerTimes),'plannerMaximumSeconds',max([0 plannerTimes]), ...
 'reservedProbeBits',broker.spentProbeBits,'deadlineMisses',deadlineMisses);
assert(broker.spentProbeBits<=cfg.innovation.probeBudgetFraction*innovation_capacity(cfg,p,bank,geo.T)+1e-6);
assert(metric.probeLostBits<=broker.spentProbeBits+1e-4);
end
