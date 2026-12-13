function out=six_intent(cmd,varargin)
%SIX_INTENT Causal direction probability in a proper global orientation.
% Intent probabilities are separate from IMM curvature probabilities. They
% are not multiplied, because both depend on the same radar history.
switch cmd
 case 'init'
  f=struct('startTime',varargin{1},'time',NaN,'yaw',NaN,'rate',0, ...
   'ready',false,'entryHeading',NaN,'entryVariance',inf,'locked',false, ...
   'consumed',false,'stableFor',0,'velocity',[],'velocityCov',[],'p',[.75;.125;.125]);out=f;
 case 'commit'
  f=varargin{1};
  if f.locked,f.consumed=true;f.stableFor=0;
  elseif f.ready,f.entryHeading=f.yaw;end
  out=f;
 case 'step'
  [f,x,P,t,cfg]=varargin{:};v=x(5:6);dt=0;
  if ~isnan(f.time),dt=max(0,t-f.time);end
  if isempty(f.velocity)
   f.velocity=v;f.velocityCov=P(5:6,5:6);
  else
   alpha=1-exp(-dt/cfg.six.velocityTimeConstant);
   f.velocity=(1-alpha)*f.velocity+alpha*v;
   f.velocityCov=(1-alpha)*f.velocityCov+alpha*P(5:6,5:6);
  end
  v=f.velocity;speed=norm(v);
  if speed<cfg.six.minSpeed
   f.time=t;out={f,f.p,false};return;
  end
  yaw=atan2(v(2),v(1));j=[-v(2),v(1)]/speed^2;
  variance=max(j*f.velocityCov*j.',cfg.six.headingFloor^2);
  if ~isnan(f.yaw) && dt>0
   rate=wrap(yaw-f.yaw)/dt;alpha=1-exp(-dt/cfg.six.rateTimeConstant);
   f.rate=(1-alpha)*f.rate+alpha*rate;
  end
  f.yaw=yaw;f.time=t;
  if ~f.ready
   if t-f.startTime>=cfg.six.entryWarmup && sqrt(variance)<=cfg.six.maxEntryStd
    f.ready=true;f.entryHeading=yaw;f.entryVariance=variance;
   else,out={f,f.p,false};return;
   end
  end
  delta=wrap(yaw-f.entryHeading);
  if ~f.locked && abs(delta)<cfg.six.lockAngle
   alpha=1-exp(-dt/cfg.six.entryAdaptTime);
   f.entryHeading=wrap(f.entryHeading+alpha*delta);
   f.entryVariance=(1-alpha)*f.entryVariance+alpha*variance;
   delta=wrap(yaw-f.entryHeading);
  elseif ~f.locked
   f.locked=true;
  end
  if f.locked && abs(delta)>cfg.six.completedAngle && abs(f.rate)<cfg.six.stableRate
   f.stableFor=f.stableFor+dt;
  else,f.stableFor=0;end
  holdTime=cfg.six.contextHold;
  if f.consumed,holdTime=cfg.six.committedHold;end
  if f.stableFor>=holdTime
   f.entryHeading=yaw;f.entryVariance=variance;f.locked=false;f.consumed=false;f.stableFor=0;delta=0;
  end
  sigma=sqrt(variance+f.entryVariance+cfg.six.headingFloor^2);edge=cfg.six.straightCone;
  left=.5*erfc((edge-delta)/(sqrt(2)*sigma));right=.5*erfc((edge+delta)/(sqrt(2)*sigma));
  % Prior-weighted direction scores retain the straight preference under
  % weak direction information; these are not calibrated IMM posteriors.
  f.p=cfg.imm.p0(:).*max([1-left-right;left;right],0);f.p=f.p/sum(f.p);
  out={f,f.p,f.ready && ~f.consumed};
 otherwise,error('lbs:IntentCommand','Unknown intent command');
end
end

function a=wrap(a)
a=atan2(sin(a),cos(a));
end
