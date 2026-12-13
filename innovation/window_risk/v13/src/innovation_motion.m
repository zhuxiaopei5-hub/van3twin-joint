function m=innovation_motion(cmd,varargin)
% Per-source block observations, robust fit, and correlated-noise uncertainty.
switch cmd
 case 'init'
  m=struct('t',[],'p',zeros(2,0),'position',[0;0],'velocity',[0;0], ...
   'positionStd',5,'velocityStd',10,'ready',false,'lastFit',-inf, ...
   'source',[],'block',-inf,'blockT',[],'blockP',zeros(2,0), ...
   'turnRate',0,'turnRateStd',.35,'time',-inf,'resets',0);
 case 'observe'
  [m,z,g,t,cfg]=varargin{1:5};
  if ~cfg.innovation.robustMotion,m=legacy(m,z,g,t,cfg);m.time=t;return;end
  if ~isequal(m.source,g)
   previous=m.velocity;n=m.resets+1;m=innovation_motion('init');m.source=g;m.velocity=previous;m.resets=n;
  end
  p=g(1:2)'+z(3)*cos(z(2))*[cos(z(1));sin(z(1))];block=floor((t+1e-10)/cfg.dT);
  if block~=m.block
   if ~isempty(m.blockT)
    m.t(end+1)=mean(m.blockT);m.p(:,end+1)=mean(m.blockP,2);
   end
   m.block=block;m.blockT=t;m.blockP=p;
  else,m.blockT(end+1)=t;m.blockP(:,end+1)=p;end
  if ~m.ready,m.position=p;m.time=t;end
  keep=m.t>=t-cfg.innovation.motionWindow;m.t=m.t(keep);m.p=m.p(:,keep);
  if t-m.lastFit<cfg.dT-1e-9,return;end
  m.lastFit=t;
  if numel(m.t)<8 || m.t(end)-m.t(1)<cfg.innovation.motionMinimumSpan,return;end
  dt=m.t(:)-t;X=[ones(numel(dt),1) dt];Y=m.p.';w=ones(size(dt));beta=X\Y;
  for iteration=1:3
   residual=Y-X*beta;distance=sqrt(sum(residual.^2,2));scale=max(.25,1.4826*median(abs(distance-median(distance))));
   w=min(1,1.345*scale./max(distance,eps));beta=(X.'*(w.*X))\(X.'*(w.*Y));
  end
  residual=Y-X*beta;sigma=max(.25,sqrt(sum(w.*sum(residual.^2,2))/max(1,2*sum(w)-4)));
  rho=sum(residual(1:end-1,:).*residual(2:end,:),'all')/max(eps,sum(residual(1:end-1,:).^2,'all'));
  rho=max(0,min(.95,rho));inflation=min(numel(dt),(1+rho)/max(.05,1-rho));
  C=(X.'*(w.*X))\eye(2);m.position=beta(1,:).';m.time=t;m.velocity=beta(2,:).';
  % Do not average away a possible persistent station-local position bias.
  R=diag([cfg.meas.sigTheta^2 cfg.meas.sigPhi^2 cfg.meas.sigD^2 cfg.meas.sigV^2]);
  if numel(varargin)>=6,R=varargin{6};end
  J=[-z(3)*cos(z(2))*sin(z(1)), -z(3)*sin(z(2))*cos(z(1)), cos(z(2))*cos(z(1)); ...
      z(3)*cos(z(2))*cos(z(1)), -z(3)*sin(z(2))*sin(z(1)), cos(z(2))*sin(z(1))];
  positionFloor=sqrt(trace(J*R(1:3,1:3)*J.')/2);
  m.positionStd=max(positionFloor,sigma*sqrt(inflation*C(1,1)));
  m.velocityStd=max(.25,sigma*sqrt(inflation*C(2,2)));
  Q=[X .5*dt.^2];quadratic=(Q.'*(w.*Q))\(Q.'*(w.*Y));CQ=(Q.'*(w.*Q))\eye(3);
  v=quadratic(2,:).';acceleration=quadratic(3,:).';speed=max(2,norm(v));
  omega=(v(1)*acceleration(2)-v(2)*acceleration(1))/speed^2;
  omegaVariance=sigma^2*inflation*CQ(3,3)/speed^2;prior=cfg.innovation.turnRatePriorStd^2;
  m.turnRateStd=sqrt(1/(1/max(1e-10,omegaVariance)+1/prior));
  m.turnRate=0;
  if abs(omega)>cfg.innovation.confidenceZ*sqrt(omegaVariance) && norm(v)>=2
   m.turnRate=max(-cfg.innovation.maxTurnRate,min(cfg.innovation.maxTurnRate,omega*prior/(prior+omegaVariance)));
  end
  m.ready=norm(m.velocity)<=cfg.innovation.maxPlanningSpeed;
 otherwise,error('lbs:MotionCommand','Unknown motion operation');
end
end
function m=legacy(m,z,g,t,cfg)
  p=g(1:2)'+z(3)*cos(z(2))*[cos(z(1));sin(z(1))];
  m.t(end+1)=t;m.p(:,end+1)=p;keep=m.t>=t-cfg.innovation.motionWindow;m.t=m.t(keep);m.p=m.p(:,keep);
  if t-m.lastFit<cfg.dT-1e-9,return;end
  m.lastFit=t;m.position=p;
  if numel(m.t)<8 || m.t(end)-m.t(1)<cfg.innovation.motionMinimumSpan,return;end
  x=[ones(numel(m.t),1),m.t(:)-t];beta=x\m.p.';residual=m.p.'-x*beta;
  sigma=max(.1,sqrt(sum(residual.^2,'all')/max(1,2*numel(m.t)-4)));
  C=(x.'*x)\eye(2);m.position=beta(1,:).';m.time=t;m.velocity=beta(2,:).';
  m.positionStd=sigma*sqrt(C(1,1));m.velocityStd=sigma*sqrt(C(2,2));
  m.ready=norm(m.velocity)<=cfg.innovation.maxPlanningSpeed;

end
