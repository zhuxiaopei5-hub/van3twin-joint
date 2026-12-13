function res=simulate_paper_handover(geo,sc,cfg,phy,K,record)
%SIMULATE_PAPER_HANDOVER Original equations plus declared local-axis convention.
% Exact event/airtime accounting matches simulate_handover. This separate
% runner preserves the already-validated geometric-extension implementation.
if nargin<6,record=false;end
G=sc.gNB;nb=geo.nb;Ni=geo.Ni;T=cfg.dT;offsets=geo.measOffsets;
assert(Ni==4 && offsets(1)==0 && all(diff(offsets)>0) && offsets(end)<T);
times=reshape(offsets(:)+(0:nb-1)*T,1,[]);[~,s]=max(geo.rsrp_cb(:,1));
tracker=paper_route_tracker('init',cfg);ptc=paper_ptc('init');
state='conn';target=0;command=inf;completion=inf;lastHO=-inf;previousServing=0;
events=zeros(0,5);interruptions=zeros(0,2);blocks=zeros(0,4);segments=zeros(0,8);
q=1;t=0;tol=1e-10;nPP=0;guards=0;beamGuards=0;active=0;observed=0;frames=0;
connected=0;goodput=0;sumBER=0;sumSNR=0;outLoS=0;out2=0;out3=0;
rec=struct('p',nan(3,Ni*nb),'upd',false(1,Ni*nb),'measurementT',times, ...
 't',(0:nb-1)*T,'serv',zeros(1,nb),'snr',nan(1,nb),'ber',nan(1,nb),'los',false(1,nb));
if record
 rec.observations=nan(4,Ni*nb);rec.estimatedPosition=nan(2,Ni*nb);
 rec.frameReady=false(1,Ni*nb);rec.entryHeading=nan(1,Ni*nb);rec.counter=zeros(1,Ni*nb);
 rec.originalActive=false(1,Ni*nb);rec.localState=nan(6,Ni*nb);
end
while t<geo.T-tol
 if strcmp(state,'prep') && t>=command-tol,state='int';end
 if strcmp(state,'int') && t>=completion-tol
  tracker=paper_route_tracker('finish',tracker);
  blocks=[blocks;tracker.blockLog repmat(s,size(tracker.blockLog,1),1)]; %#ok<AGROW>
  guards=guards+tracker.guardCount;frames=frames+double(tracker.frame.ready);
  if target==previousServing && completion-lastHO<1.5,nPP=nPP+1;end
  previousServing=s;s=target;lastHO=completion;state='conn';command=inf;completion=inf;
  tracker=paper_route_tracker('init',cfg);ptc=paper_ptc('init');
 end
 l=min(nb,floor((t+tol)/T)+1);
 if q<=numel(times) && abs(t-times(q))<tol
  i=mod(q-1,Ni)+1;l=floor((q-1)/Ni)+1;candidate=0;
  if ~strcmp(state,'int')
   [z,R]=radar_observation(geo,l,i,G(s,:),cfg);
   o=paper_route_tracker('step',tracker,z,R,G(s,:),t,l,i,cfg);
   tracker=o{1};pos=o{2};p=o{3};eligible=o{4};observed=observed+1;active=active+tracker.originalActive;
   rec.p(:,q)=p;rec.upd(q)=eligible;
   allowed=strcmp(state,'conn') && t-lastHO>=cfg.handover.minInterval;
   if allowed && eligible && tracker.frame.ready
    [~,man]=max(p);c=alignedTarget(G,s,pos,tracker.frame.heading,man,cfg.blockLen);
    condition=c>0;
    if man==1 && c>0
     xyz=[pos;cfg.hUE];condition=norm(G(c,:)'-xyz)+cfg.dOffset<norm(G(s,:)'-xyz);
    end
    o=paper_ptc('step',ptc,p,c,condition,K,cfg.paper.counterConvention);ptc=o{1};candidate=o{2};
   elseif strcmp(cfg.paper.counterConvention,'consecutive_text')
    ptc=paper_ptc('init');
   end
   if record
    rec.observations(:,q)=z;rec.estimatedPosition(:,q)=pos;
    rec.frameReady(q)=tracker.frame.ready;rec.entryHeading(q)=tracker.frame.heading;
    rec.counter(q)=max(ptc.counts);rec.originalActive(q)=tracker.originalActive;
    if tracker.originalActive,rec.localState(:,q)=tracker.x;end
   end
   if candidate>0
    k=size(events,1)+1;duration=geo.TintIsac(mod(k-1,numel(geo.TintIsac))+1);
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
 'model','Printed six-state equations with causal local-axis reconstruction', ...
 'observations',observed,'originalActiveObservations',active,'domainGuardObservations',guards, ...
 'beamPredictionGuards',beamGuards,'acquiredFrames',frames);
if record
 rec.hoT=events(done,3).';rec.hoPair=events(done,4:5);rec.segments=segments;rec.paperBlocks=blocks;
 rec.paperBlockCount=zeros(1,nb);for k=1:size(blocks,1),rec.paperBlockCount(blocks(k,1))=rec.paperBlockCount(blocks(k,1))+blocks(k,2);end
 res.rec=rec;
end
end

function c=alignedTarget(G,s,pos,heading,man,B)
% Target selection convention is inherited from the existing reconstruction;
% the paper does not publish its exact candidate-selection implementation.
angles=heading+[0 pi/2 -pi/2];u=[cos(angles(man));sin(angles(man))];c=0;best=inf;
for k=1:size(G,1)
 if k==s,continue;end
 delta=G(k,1:2)'-pos;longitudinal=delta.'*u;lateral=abs(delta(1)*u(2)-delta(2)*u(1));
 if longitudinal<15 || longitudinal>1.4*B || lateral>.45*B,continue;end
 score=lateral^2+.25*(longitudinal-.55*B)^2;
 if score<best,best=score;c=k;end
end
end
