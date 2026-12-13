function path=rollout_dist_reference(st,action,cfg)
% Causal CV-model continuation, including subsequent distance-counter events.
H=cfg.innovation.horizon;tol=1e-10;epochs=floor(st.time/cfg.dT)-1:ceil((st.time+H)/cfg.dT)+1;
times=reshape(cfg.measOffsets(:)+epochs*cfg.dT,1,[])-st.time;
times=times(times>tol & times<H-tol);times=[0 times];q=1;t=0;
motionPositions=innovation_motion_path(st,times);
s=st.serving;counts=st.dtc;state=0;target=0;command=inf;finish=inf;
protected=-inf(size(st.G,1),1);
if isfield(st,'vetoUntil'),protected=st.vetoUntil-st.time;end
returnProtected=-inf(size(protected));
if cfg.innovation.returnHoldDown>0 && isfield(st,'returnProtectionUntil')
 returnProtected=st.returnProtectionUntil-st.time;protected=max(protected,returnProtected);
end
force=ismember(action.kind,{'switch','recovery_switch','resume'});forced=false;events=zeros(0,5);segments=zeros(0,3);
while t<H-tol
 if state==1 && t>=command-tol,state=2;end
 if state==2 && t>=finish-tol
  if cfg.innovation.returnHoldDown>0 && ~strcmp(action.kind,'baseline')
   returnProtected(s)=max(returnProtected(s),t+cfg.innovation.returnHoldDown);protected(s)=max(protected(s),returnProtected(s));
  end
  s=target;state=0;command=inf;finish=inf;counts(:)=0;
 end
 if force && ~forced && t>=action.delay-tol && state~=0,forced=true;end
 observation=q<=numel(times) && abs(t-times(q))<tol;
 if observation
  if t>tol && state==0
   pos=motionPositions(:,q);dist=sqrt(sum((st.G-[pos;cfg.hUE].').^2,2));
   condition=dist+cfg.dOffset<dist(s);condition(s)=false;
   counts(condition)=counts(condition)+1;counts(~condition)=0;
  end
  q=q+1;
 end
 candidate=0;
 if state==0
  if force && ~forced && t>=action.delay-tol
   forced=true;
   if ismember(action.kind,{'switch','recovery_switch'}) && s==st.serving
    limit=H;if isfield(action,'protectionEnd'),limit=action.protectionEnd;end
    if cfg.innovation.returnHoldDown<=0 || returnProtected(action.target)<=t+tol
     candidate=action.target;protected(s)=max(protected(s),limit);
    end
   end
  end
  activation=cfg.innovation.computeDelay;
  if isfield(action,'activationDelay'),activation=action.activationDelay;end
  activated=t>=activation-tol && ~strcmp(action.kind,'baseline');
  if activated && s~=st.serving,forced=true;activated=false;end
  paused=activated && ((force && ~forced) || (ismember(action.kind,{'probe_defer','brief_defer'}) && t<action.delay-tol));
  if isfield(st,'controlHold') && t<st.controlHold-tol,paused=true;end
  if candidate==0 && ~paused
   possible=find(counts>=max(1,st.K));possible(possible==s)=[];
   % Keep a committed intervention in the incumbent continuation. The DIST
   % comparator can release it only after the same control latency. A
   % positive forced switch can override a veto explicitly.
   if ~strcmp(action.kind,'baseline') || t<cfg.innovation.computeDelay-tol
    possible(protected(possible)>t+tol)=[];
   end
   endDelay=H;if isfield(action,'endDelay'),endDelay=action.endDelay;end
   if activated && (strcmp(action.kind,'defer') || (strcmp(action.kind,'probe_defer') && t>=action.delay-tol && t<endDelay-tol) || (strcmp(action.kind,'brief_defer') && t>=action.delay-tol && t<action.endDelay-tol))
    possible(possible==action.target)=[];
   end
   if ~isempty(possible),candidate=possible(1);end
  end
  if candidate>0 && candidate~=s
   dispatch=0;if cfg.innovation.modelDispatchTiming && ~strcmp(action.kind,'baseline'),dispatch=cfg.innovation.dispatchDecisionDelay;end
   target=candidate;command=t+dispatch+cfg.T_prepISAC;finish=command+cfg.innovation.handoverInterruptionPrior;state=1;
   events(end+1,:)=[t command finish s target]; %#ok<AGROW>
  end
 end
 nextObs=inf;if q<=numel(times),nextObs=times(q);end
 nextProtocol=inf;if state==1,nextProtocol=command;elseif state==2,nextProtocol=finish;end
 nextForce=inf;if (force && ~forced) || (ismember(action.kind,{'probe_defer','brief_defer'}) && t<action.delay-tol),nextForce=action.delay;end
 activation=cfg.innovation.computeDelay;if isfield(action,'activationDelay'),activation=action.activationDelay;end
 if ~strcmp(action.kind,'baseline') && t<activation-tol,nextForce=min(nextForce,activation);end
 if strcmp(action.kind,'brief_defer') && t<action.endDelay-tol,nextForce=min(nextForce,action.endDelay);end
 if strcmp(action.kind,'probe_defer') && isfield(action,'endDelay') && t<action.endDelay-tol,nextForce=min(nextForce,action.endDelay);end
 if isfield(st,'controlHold') && t<st.controlHold-tol,nextForce=min(nextForce,st.controlHold);end
 expiry=protected(protected>t+tol);if ~isempty(expiry),nextForce=min(nextForce,min(expiry));end
 next=min([nextObs nextProtocol nextForce H]);assert(next>t+tol/10,'lbs:RolloutClock', ...
  'Rollout stalled t=%.12g next=%.12g state=%d action=%s delay=%.12g',t,next,state,action.kind,action.delay);
 cell=s;if state==2,cell=0;end
 if ~isempty(segments) && segments(end,3)==cell,segments(end,2)=next;
 else,segments(end+1,:)=[t next cell];end %#ok<AGROW>
 t=next;
end
path=struct('segments',segments,'events',events,'terminalServing',s,'terminalProtocol',state);
end
