function res=run_online(geo,sc,cfg,phy,K,record,atlas,mode)
%SIMULATE_PAPER_HANDOVER Original equations plus declared local-axis convention.
% Exact event/airtime accounting matches simulate_handover. This separate
% runner preserves the already-validated geometric-extension implementation.
if nargin<6,record=false;end
init=struct('age',0,'goal',0);stateLink=init;pending=0;decisions=zeros(0,8);
G=sc.gNB;nb=geo.nb;Ni=geo.Ni;T=cfg.dT;offsets=geo.measOffsets;
assert(Ni==4 && offsets(1)==0 && all(diff(offsets)>0) && offsets(end)<T);
times=reshape(offsets(:)+(0:nb-1)*T,1,[]);[~,s]=max(geo.rsrp_cb(:,1));
tracker=paper_route_tracker('init',cfg);policy=map_policy('init',size(G,1));
state='conn';target=0;command=inf;completion=inf;lastHO=-inf;previousServing=0;
events=zeros(0,5);eventReasons=zeros(0,1);interruptions=zeros(0,2);blocks=zeros(0,4);segments=zeros(0,8);
held=[];beamTime=-inf;logBeam=zeros(0,4);q=1;t=0;tol=1e-10;nPP=0;guards=0;beamGuards=0;active=0;observed=0;frames=0;
connected=0;goodput=0;sumBER=0;sumSNR=0;outLoS=0;out2=0;out3=0;
poorRun=0;connectedPoorRun=0;longestPoor=0;longestConnectedPoor=0;
rec=struct('p',nan(3,Ni*nb),'upd',false(1,Ni*nb),'measurementT',times, ...
 't',(0:nb-1)*T,'serv',zeros(1,nb),'snr',nan(1,nb),'ber',nan(1,nb),'los',false(1,nb));
if record
 rec.observations=nan(4,Ni*nb);rec.estimatedPosition=nan(2,Ni*nb);
 rec.frameReady=false(1,Ni*nb);rec.entryHeading=nan(1,Ni*nb);rec.counter=zeros(1,Ni*nb);rec.trace=zeros(8,Ni*nb);
 rec.originalActive=false(1,Ni*nb);rec.localState=nan(6,Ni*nb);
 rec.acceptedTurn=false(1,Ni*nb);rec.motionHeading=nan(1,Ni*nb);rec.policyReason=zeros(1,Ni*nb);
end
while t<geo.T-tol
 if strcmp(state,'prep') && t>=command-tol,state='int';end
 if strcmp(state,'int') && t>=completion-tol
  tracker=paper_route_tracker('finish',tracker);stateLink=init;pending=0;
  blocks=[blocks;tracker.blockLog repmat(s,size(tracker.blockLog,1),1)]; %#ok<AGROW>
  guards=guards+tracker.guardCount;frames=frames+double(tracker.frame.ready);
  if target==previousServing && completion-lastHO<1.5,nPP=nPP+1;end
  held=[];beamTime=-inf;
  if cfg.xn && ~isempty(transfer)
   dxyz=transfer(1:3)-G(target,:)';held=[atan2(dxyz(2),dxyz(1));atan2(dxyz(3),norm(dxyz(1:2)))];beamTime=transfer(4);
  end
  previousServing=s;s=target;lastHO=completion;state='conn';command=inf;completion=inf;
  tracker=paper_route_tracker('init',cfg);
 end
 l=min(nb,floor((t+tol)/T)+1);
 if q<=numel(times) && abs(t-times(q))<tol
  i=mod(q-1,Ni)+1;l=floor((q-1)/Ni)+1;candidate=0;
  if ~strcmp(state,'int')
   % Block prior at the first available instant. Never feed this block's z into it.
   if isempty(held) || i==1
    if ~isempty(tracker.kf)
     angles0=paper_route_tracker('beam',tracker,G(s,:),t,cfg);held=angles0(1:2);beamTime=tracker.time;
    end
   end
   [z,R]=radar_observation(geo,l,i,G(s,:),cfg);
   o=paper_route_tracker('step',tracker,z,R,G(s,:),t,l,i,cfg);
   tracker=o{1};pos=o{2};p=o{3};eligible=o{4};observed=observed+1;active=active+tracker.originalActive;
   rec.p(:,q)=p;rec.upd(q)=eligible;
   allowed=strcmp(state,'conn') && t-lastHO>=cfg.handover.minInterval;
   po=map_policy('step',policy,z,R,G(s,:),G,s,t,l,tracker,p,eligible,allowed,K,cfg);
   policy=po{1};candidate=po{2};decision=po{3};
   if record
    rec.observations(:,q)=z;rec.estimatedPosition(:,q)=pos;
    rec.frameReady(q)=tracker.frame.ready;rec.entryHeading(q)=tracker.frame.heading;
    rec.counter(q)=decision.ptc;
    rec.trace(:,q)=[s;decision.dominantModel;decision.directionTarget;decision.validNow;policy.ptc.counts;candidate];
    if candidate>0,assert(decision.validNow && decision.ptc>=max(1,K) && decision.directionTarget==candidate);end
    rec.originalActive(q)=tracker.originalActive;
    rec.acceptedTurn(q)=decision.turnAccepted;rec.motionHeading(q)=decision.heading;rec.policyReason(q)=decision.reason;
    if tracker.originalActive,rec.localState(:,q)=tracker.x;end
   end
   if candidate>0,pending=candidate;end
   candidate=0;
   if i==1 && allowed && t-lastHO>=0.4 && l>1
    % One-block old noisy measurement of scheduled SS sweeps. No on-demand observations.
    ss=geo.snr_cb(:,l-1)+geo.rsrpNoise(:,l-1);
    [stateLink,candidate,row]=timing_step(stateLink,s,decision.distancePosition,policy.heading,pending,policy.dtc,ss,G,atlas,K,mode);
    if ~isempty(row),decisions(end+1,:)=[t row];end
    pending=0;
   end
   if candidate>0
    transfer=[pos;G(s,3)+tracker.kf.x(3)*sin(tracker.kf.x(2));t];
    eventReasons(end+1,1)=row(5);policy=map_policy('commit',policy,t,decision.reason,cfg);
    k=size(events,1)+1;duration=geo.TintIsac(k);
    target=candidate;command=t+cfg.T_prepISAC;completion=command+duration;state='prep';
    events(end+1,:)=[t command completion s target]; %#ok<AGROW>
    if command<geo.T,interruptions(end+1,:)=[command min(completion,geo.T)];end %#ok<AGROW>
   end
  end
  q=q+1;
  if strcmp(state,'prep') && command<=t+tol,state='int';end
  if strcmp(state,'int') && completion<=t+tol,continue;end
 end
 nextSample=inf;if q<=numel(times),nextSample=times(q);end
 nextEvent=inf;if strcmp(state,'prep'),nextEvent=command;elseif strcmp(state,'int'),nextEvent=completion;end
 next=min([nextSample nextEvent geo.T]);assert(next>t+tol/10,'Simulation clock stalled');
 dt=next-t;l=min(nb,floor((t+tol)/T)+1);
 if strcmp(state,'int')
  snr=NaN;los=false;ber=NaN;bler=NaN;resource=0;serving=0;
 else
  if isempty(tracker.kf),snr=geo.snr_cb(s,l);
  else
   angles=paper_route_tracker('beam',tracker,G(s,:),t,cfg);
   beamGuards=beamGuards+angles(3);
   az=angles(1)-sc.gNBpsi(s);beam=upa_steering(atan2(sin(az),cos(az)),angles(2),cfg.NgNB);
   h=double(geo.h_snr(:,s,l));snr=10*log10(max(abs(h.'*beam)^2,1e-10));
  end
  value=min(max(snr,phy.snr_dB(1)),phy.snr_dB(end));
  ber=interp1(phy.snr_dB,phy.ber,value,'linear');bler=interp1(phy.snr_dB,phy.bler,value,'linear');
  los=geo.los(s,l);resource=1;serving=s;connected=connected+dt;goodput=goodput+dt*(1-bler);
  sumBER=sumBER+dt*ber;sumSNR=sumSNR+dt*snr;outLoS=outLoS+dt*double(~los);
  out2=out2+dt*double(ber>1e-2);out3=out3+dt*double(ber>1e-3);
 end
 if serving==0 || ber>1e-2,poorRun=poorRun+dt;else,poorRun=0;end
 if serving>0 && ber>1e-2,connectedPoorRun=connectedPoorRun+dt;else,connectedPoorRun=0;end
 longestPoor=max(longestPoor,poorRun);longestConnectedPoor=max(longestConnectedPoor,connectedPoorRun);
 if serving==0 || isempty(held)
  logBeam(end+1,:)=[NaN NaN NaN 0];
 else
  assert(beamTime<t);logBeam(end+1,:)=[held(:)' beamTime s];
 end
 if record,segments(end+1,:)=[t next serving snr los ber bler resource];end %#ok<AGROW>
 if abs(t-(l-1)*T)<tol,rec.snr(l)=snr;rec.ber(l)=ber;rec.los(l)=los;rec.serv(l)=serving;end
 t=next;
end
tracker=paper_route_tracker('finish',tracker);blocks=[blocks;tracker.blockLog repmat(s,size(tracker.blockLog,1),1)];
guards=guards+tracker.guardCount;frames=frames+double(tracker.frame.ready);
Tint=sum(interruptions(:,2)-interruptions(:,1));assert(abs(connected+Tint-geo.T)<1e-7);
done=events(:,3)<=geo.T+tol;completedDurations=events(done,3)-events(done,2);
res=struct('nHO',sum(done),'nTriggered',size(events,1),'T',geo.T,'rate',sum(done)/geo.T, ...
 'pingpong',nPP,'nDeferred',0,'Tint',Tint,'intPct',100*Tint/geo.T, ...
 'meanTint',mean(completedDurations),'connectedTime',connected,'dataTime',connected,'probeTime',0, ...
 'losOut',outLoS/max(connected,eps),'berOut2',out2/max(connected,eps),'berOut3',out3/max(connected,eps), ...
 'meanBER',sumBER/max(connected,eps),'meanSNR',sumSNR/max(connected,eps), ...
 'thr',(.7/cfg.slot)*phy.tbs/1e6*goodput/geo.T,'events',events, ...
 'interruptionIntervals',interruptions,'probeEvents',zeros(0,4), ...
 'model',['Printed six-state core; target policy ' cfg.target.mode],'eventReasons',eventReasons, ...
 'observations',observed,'originalActiveObservations',active,'domainGuardObservations',guards, ...
 'beamPredictionGuards',beamGuards,'acquiredFrames',frames);
res.longestPoorOrInterruptedSeconds=longestPoor;res.decisions=decisions;res.longestPoorConnectedSeconds=longestConnectedPoor;
res.poorConnectedSeconds=out2;
if record
 rec.beams=logBeam;rec.hoT=events(done,3).';rec.hoPair=events(done,4:5);rec.segments=segments;rec.paperBlocks=blocks;
 rec.paperBlockCount=zeros(1,nb);for k=1:size(blocks,1),rec.paperBlockCount(blocks(k,1))=rec.paperBlockCount(blocks(k,1))+blocks(k,2);end
 res.rec=rec;
end
end
