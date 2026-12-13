function m=innovation_motion(cmd,varargin)
switch cmd
 case 'init',m=struct('t',[],'p',zeros(2,0),'position',[0;0],'velocity',[0;0], ...
   'positionStd',5,'velocityStd',10,'ready',false,'lastFit',-inf);
 case 'observe'
  [m,z,g,t,cfg]=varargin{:};p=g(1:2)'+z(3)*cos(z(2))*[cos(z(1));sin(z(1))];
  m.t(end+1)=t;m.p(:,end+1)=p;keep=m.t>=t-cfg.innovation.motionWindow;m.t=m.t(keep);m.p=m.p(:,keep);
  if t-m.lastFit<cfg.dT-1e-9,return;end
  m.lastFit=t;m.position=p;
  if numel(m.t)<8 || m.t(end)-m.t(1)<cfg.innovation.motionMinimumSpan,return;end
  x=[ones(numel(m.t),1),m.t(:)-t];beta=x\m.p.';residual=m.p.'-x*beta;
  sigma=max(.1,sqrt(sum(residual.^2,'all')/max(1,2*numel(m.t)-4)));
  C=(x.'*x)\eye(2);m.position=beta(1,:).';m.velocity=beta(2,:).';
  m.positionStd=sigma*sqrt(C(1,1));m.velocityStd=sigma*sqrt(C(2,2));
  m.ready=norm(m.velocity)<=cfg.innovation.maxPlanningSpeed;
 otherwise,error('lbs:MotionCommand','Unknown motion operation');
end
end
