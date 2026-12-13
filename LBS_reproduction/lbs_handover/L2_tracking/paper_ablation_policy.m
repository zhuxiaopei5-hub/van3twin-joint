function out=paper_ablation_policy(cmd,varargin)
%PAPER_TARGET_POLICY Observable-motion guard and Algorithm-1 recovery.
% Inputs contain observations, sensor pose, original tracker and cell poses.
% No true trajectory, channel/LoS arrays, future samples or intent labels.
switch cmd
 case 'init'
  n=varargin{1};out=struct('times',[],'positions',zeros(2,0),'weights',zeros(2,2,0), ...
   'fitBlock',-1,'ready',false,'heading',NaN,'headingStd',inf,'change',0,'changeStd',inf, ...
   'dtc',zeros(n,1),'ptc',paper_ptc('init'),'turnUntil',-inf,'lastServing',0, ...
   'commitActive',false,'commitHeading',NaN,'commitHeadingStd',inf,'commitTime',-inf, ...
   'pendingHeading',NaN,'pendingHeadingStd',inf,'pendingManeuver',1, ...
   'turnFrameChecked',false,'turnFrameValid',false);
 case 'commit'
  [f,t,reason,cfg]=varargin{:};maneuver=f.pendingManeuver;
  if reason==1,maneuver=f.ptc.lastModel;end
  f.dtc(:)=0;f.ptc=paper_ptc('init');f.pendingManeuver=1;
  if maneuver>1 && cfg.ablation.turnCommit
   f.turnUntil=t+cfg.target.turnHold;f.commitActive=true;
   f.commitHeading=f.pendingHeading;f.commitHeadingStd=f.pendingHeadingStd;f.commitTime=t;
  end
  out=f;
 case 'step'
  [f,z,R,g,G,serving,t,l,tracker,p,eligible,allowed,K,cfg]=varargin{:};
  f=observeMotion(f,z,R,g,t,l,cfg);
  if f.commitActive
   settled=f.ready && t>=f.turnUntil && abs(wrap(f.heading-f.commitHeading))<cfg.target.completedTurnCone && ...
    abs(f.change)<=cfg.target.turnChange+cfg.target.confidenceZ*f.changeStd;
   contradicted=f.ready && abs(wrap(f.heading-f.commitHeading))>deg2rad(100)+cfg.target.confidenceZ*f.headingStd;
   if settled || contradicted || t-f.commitTime>=cfg.target.maximumTurnCommit,f.commitActive=false;end
  end
  if serving~=f.lastServing
   f.dtc(:)=0;f.ptc=paper_ptc('init');f.lastServing=serving;
   f.turnFrameChecked=false;f.turnFrameValid=false;
  end
  % A frame fitted during an ongoing corner has no observed straight-entry
  % axis. Applying a further full 90-degree model turn from that partial axis
  % can skip a nearby station for a distant transverse one. Only permit turn
  % extrapolation when the first ready motion fit supports a straight entry.
  % DTC recovery remains available for frames acquired within a corner.
  if tracker.frame.ready && f.ready && ~f.turnFrameChecked
   sigma=hypot(f.headingStd,tracker.frame.headingStd);
   f.turnFrameValid=abs(f.change)<=cfg.target.completedTurnCone && ...
    abs(f.change)<=cfg.target.turnChange+cfg.target.confidenceZ*f.changeStd && ...
    abs(wrap(f.heading-tracker.frame.heading))<=cfg.target.completedTurnCone+cfg.target.confidenceZ*sigma;
   f.turnFrameChecked=true;
  end
  candidate=0;reason=0;[~,man]=max(p);turnAccepted=false;directionTarget=0;
  if allowed && eligible && tracker.frame.ready && man>1
   turnAccepted=strcmp(cfg.target.mode,'aligned_only') || ~cfg.ablation.motionGuard;
   if ~turnAccepted && f.turnFrameValid && f.ready && t>=f.turnUntil && ~f.commitActive
    direction=1;if man==3,direction=-1;end
    deltaHeading=wrap(f.heading-tracker.frame.heading)*direction;
    sigmaHeading=hypot(f.headingStd,tracker.frame.headingStd);
    turnAccepted=deltaHeading>cfg.target.turnAngle+cfg.target.confidenceZ*sigmaHeading && ...
     direction*f.change>cfg.target.turnChange+cfg.target.confidenceZ*f.changeStd;
   end
  end
  polar=tracker.kf.x;distancePos=g(1:2)'+polar(3)*cos(polar(2))*[cos(polar(1));sin(polar(1))];
  distance=sqrt(sum((G-[distancePos;cfg.hUE].').^2,2));
  condition=distance+cfg.dOffset<distance(serving);condition(serving)=false;
  % During statistically stable straight motion, a closer roadside station
  % on a transverse road is not a recovery target. Allow stations behind the
  % UE as well, so a mistaken forward attachment can still be recovered.
  committed=strcmp(cfg.target.mode,'guarded') && cfg.ablation.turnCommit && f.commitActive;
  anticipated=strcmp(cfg.target.mode,'guarded') && cfg.ablation.motionGuard && turnAccepted;
  stable=f.ready && abs(f.change)<=cfg.target.turnChange+cfg.target.confidenceZ*f.changeStd;
  if strcmp(cfg.target.mode,'guarded') && cfg.ablation.motionGuard && (committed || anticipated || stable)
   if committed,recoveryHeading=f.commitHeading;sigma=f.commitHeadingStd;
   elseif anticipated,offset=[0 pi/2 -pi/2];recoveryHeading=tracker.frame.heading+offset(man);sigma=tracker.frame.headingStd;
   else,recoveryHeading=f.heading;sigma=f.headingStd;end
   u=[cos(recoveryHeading);sin(recoveryHeading)];delta=G(:,1:2)-distancePos.';
   along=delta*u;cross=abs(delta(:,1)*u(2)-delta(:,2)*u(1));
   corridor=cfg.target.corridorWidth+abs(along)*tan(cfg.target.confidenceZ*sigma);
   condition=condition & cross<=corridor;
   if committed || anticipated,condition=condition & along>0;end
   if anticipated && ~committed
    bearing=atan2(delta(:,2),delta(:,1));condition=condition & abs(wrap(bearing-f.heading))<=cfg.target.currentBearingCone;
   end
  end
  if allowed
   f.dtc(condition)=f.dtc(condition)+1;f.dtc(~condition)=0;
  else,f.dtc(:)=0;f.ptc=paper_ptc('init');end
  if allowed && eligible && tracker.frame.ready && ~committed
   heading=tracker.frame.heading;
   if man==1 && f.ready,heading=f.heading;end
   if man==1 || turnAccepted
    directionTarget=alignedTarget(G,serving,tracker.position,heading,man,cfg);
    valid=directionTarget>0;
    if man>1 && valid && strcmp(cfg.target.mode,'guarded') && cfg.ablation.motionGuard
     targetVector=G(directionTarget,1:2)'-tracker.position;
     valid=abs(wrap(atan2(targetVector(2),targetVector(1))-f.heading))<=cfg.target.currentBearingCone;
    end
    if man==1 && valid
     xyz=[tracker.position;cfg.hUE];valid=norm(G(directionTarget,:)'-xyz)+cfg.dOffset<norm(G(serving,:)'-xyz);
    end
    o=paper_ptc('step',f.ptc,p,directionTarget,valid,K,cfg.paper.counterConvention);f.ptc=o{1};candidate=o{2};
    if candidate>0
     reason=1;offset=[0 pi/2 -pi/2];f.pendingHeading=heading+offset(man);f.pendingHeadingStd=tracker.frame.headingStd;
    end
   else,f.ptc=paper_ptc('init');end
  elseif strcmp(cfg.paper.counterConvention,'consecutive_text'),f.ptc=paper_ptc('init');end
  if candidate==0 && allowed && strcmp(cfg.target.mode,'guarded') && cfg.ablation.distanceRecovery
   possible=find(f.dtc>=max(1,K));
   if ~isempty(possible),[~,j]=min(distance(possible));candidate=possible(j);reason=2;end
  end
  % A DTC event can win the race to the same, motion-confirmed outgoing
  % target before PTC reaches K. Preserve that turn context across the
  % serving change as well; the trigger type does not change its direction.
  if candidate>0
   f.pendingManeuver=1;
   if man>1 && tracker.frame.ready
    offset=[0 pi/2 -pi/2];proposedHeading=tracker.frame.heading+offset(man);
    direction=1;if man==3,direction=-1;end
    vector=G(candidate,1:2)'-distancePos;
    coherentRecovery=reason==2 && f.turnFrameValid && isfinite(f.heading) && ...
     direction*wrap(f.heading-tracker.frame.heading)>0 && direction*f.change>0 && ...
     abs(wrap(atan2(vector(2),vector(1))-proposedHeading))<=cfg.target.directionCone;
    if turnAccepted || coherentRecovery
     f.pendingManeuver=man;f.pendingHeading=proposedHeading;f.pendingHeadingStd=tracker.frame.headingStd;
    end
   end
  end
  detail=struct('reason',reason,'dominantModel',man,'turnAccepted',turnAccepted, ...
   'directionTarget',directionTarget,'distancePosition',distancePos,'motionReady',f.ready, ...
   'heading',f.heading,'headingStd',f.headingStd,'change',f.change,'changeStd',f.changeStd, ...
   'ptc',max(f.ptc.counts),'dtc',max(f.dtc),'turnFrameValid',f.turnFrameValid);
  out={f,candidate,detail};
 otherwise,error('lbs:TargetPolicyCommand','Unknown target policy command');
end
end

function f=observeMotion(f,z,R,g,t,l,cfg)
ct=cos(z(1));st=sin(z(1));cp=cos(z(2));sp=sin(z(2));d=z(3);
p=g(1:2)'+d*cp*[ct;st];J=[-d*cp*st -d*sp*ct cp*ct 0;d*cp*ct -d*sp*st cp*st 0];
C=J*R*J.'+1e-8*eye(2);f.times(end+1)=t;f.positions(:,end+1)=p;f.weights(:,:,end+1)=C\eye(2);
keep=f.times>=t-cfg.target.motionWindow;f.times=f.times(keep);f.positions=f.positions(:,keep);f.weights=f.weights(:,:,keep);
if f.fitBlock==l,return;end
f.fitBlock=l;half=t-cfg.target.motionWindow/2;
[v1,P1,ok1]=fitVelocity(f,f.times<half,cfg);[v2,P2,ok2]=fitVelocity(f,f.times>=half,cfg);
f.ready=ok1 && ok2;
if ~f.ready,return;end
h1=atan2(v1(2),v1(1));h2=atan2(v2(2),v2(1));
a1=[-v1(2);v1(1)]/norm(v1)^2;a2=[-v2(2);v2(1)]/norm(v2)^2;
s1=sqrt(max(0,a1.'*P1*a1));s2=sqrt(max(0,a2.'*P2*a2));
f.heading=h2;f.headingStd=s2;f.change=wrap(h2-h1);f.changeStd=hypot(s1,s2);
f.ready=s2<=cfg.target.maximumHeadingStd;
end

function [v,P,ok]=fitVelocity(f,mask,cfg)
v=zeros(2,1);P=inf(2);times=f.times(mask);ok=false;
if numel(times)<4 || times(end)-times(1)<cfg.target.minimumHalfSpan,return;end
indices=find(mask);tau=reshape(times-times(end),1,1,[]);W=f.weights(:,:,indices);
S0=sum(W,3);S1=sum(W.*tau,3);S2=sum(W.*tau.^2,3);
Y=pagemtimes(W,reshape(f.positions(:,indices),2,1,[]));
A=[S0 S1;S1 S2];b=[sum(Y,3);sum(Y.*tau,3)];
if rcond(A)<1e-12,return;end
beta=A\b;covariance=A\eye(4);v=beta(3:4);P=covariance(3:4,3:4);ok=norm(v)>=cfg.target.minimumSpeed;
end

function c=alignedTarget(G,s,pos,heading,man,cfg)
angles=heading+[0 pi/2 -pi/2];u=[cos(angles(man));sin(angles(man))];c=0;best=inf;
for k=1:size(G,1)
 if k==s,continue;end
 delta=G(k,1:2)'-pos;along=delta.'*u;cross=abs(delta(1)*u(2)-delta(2)*u(1));
 if along<=0 || cross>along*tan(cfg.target.directionCone),continue;end
 if man==1 && cross>cfg.target.corridorWidth,continue;end
 score=norm([delta;G(k,3)-cfg.hUE]);
 if score<best,best=score;c=k;end
end
end

function a=wrap(a)
a=atan2(sin(a),cos(a));
end
