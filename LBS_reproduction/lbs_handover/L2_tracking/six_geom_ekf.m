function out=six_geom_ekf(cmd,varargin)
%SIX_GEOM_EKF Explicit geometric extension, NOT the printed six-state model.
% State [azimuth,elevation,worldX,worldY,trueVx,trueVy]. Angular states are
% constrained by position; raw four-dimensional radar observations update
% the filter once. All four samples share a single block prediction.
switch cmd
 case 'init'
  [z,R,g,cfg]=varargin{:};c=cos(z(2));s=sin(z(2));ct=cos(z(1));st=sin(z(1));
  xy=g(1:2)'+z(3)*c*[ct;st];v=-z(4)*c*[ct;st];
  J=[-z(3)*c*st,-z(3)*s*ct,c*ct,0;z(3)*c*ct,-z(3)*s*st,c*st,0];
  P4=blkdiag(J*R*J.'+1e-8*eye(2),cfg.tracking.initialVelocityStd^2*eye(2));
  [x,B]=embed([xy;v],g,cfg);P=B*P4*B.';
  f.x=repmat(x,1,3);f.P=repmat(P,1,1,3);f.p=cfg.imm.p0(:);
  f.combined=x;f.covariance=P;out=f;
 case 'begin'
  [f,g,cfg]=varargin{:};b.cfg=cfg;b.g=g;b.previous=f;b.count=0;
  b.prior=imm_transition(cfg).'*f.p;b.pred=zeros(6,3);b.cov=zeros(6,6,3);
  T=cfg.dT;q=cfg.six.accelerationDensity^2;
  Q4=q*[T^3/3*eye(2),T^2/2*eye(2);T^2/2*eye(2),T*eye(2)];
  for m=1:3
   [x,F,B]=model(f.x(:,m),m,g,cfg);
   b.pred(:,m)=x;b.cov(:,:,m)=F*f.P(:,:,m)*F.'+B*Q4*B.';
  end
  b.states=zeros(6,3,0);b.covariances=zeros(6,6,3,0);
  b.p=zeros(3,0);b.fused=zeros(6,0);b.fusedCov=zeros(6,6,0);out=b;
 case 'observe'
  [b,z,R]=varargin{:};X=zeros(6,3);P=zeros(6,6,3);L=zeros(3,1);
  for m=1:3
   xp=b.pred(:,m);Pp=b.cov(:,:,m);[zp,H]=measurement(xp,b.g,b.cfg);
   residual=z-zp;residual(1)=wrap(residual(1));S=H*Pp*H.'+R;S=(S+S.')/2;
   gain=(Pp*H.')/S;x=xp+gain*residual;A=eye(6)-gain*H;
   Pm=A*Pp*A.'+gain*R*gain.';
   [X(:,m),B]=embed(x(3:6),b.g,b.cfg);P(:,:,m)=B*Pm(3:6,3:6)*B.';
   C=chol(S,'lower');L(m)=-.5*norm(C\residual)^2-sum(log(diag(C)))-2*log(2*pi);
  end
  logw=log(max(b.prior,realmin))+L;w=exp(logw-max(logw));w=w/sum(w);
  [x,Pmix]=fuse(X,P,w,b.g,b.cfg);
  n=b.count+1;b.count=n;b.states(:,:,n)=X;b.covariances(:,:,:,n)=P;
  b.p(:,n)=w;b.fused(:,n)=x;b.fusedCov(:,:,n)=Pmix;
  out={b,x,w,Pmix};
 case 'finish'
  b=varargin{1};assert(b.count>0,'lbs:EmptySixBlock','No observations in block');f=b.previous;
  for m=1:3
   u=mean(b.states(3:6,m,:),3);[f.x(:,m),B]=embed(u,b.g,b.cfg);
   P=mean(b.covariances(3:6,3:6,m,:),4);f.P(:,:,m)=B*P*B.';
  end
  f.p=mean(b.p,2);[f.combined,B]=embed(mean(b.fused(3:6,:),2),b.g,b.cfg);
  f.covariance=B*mean(b.fusedCov(3:6,3:6,:),3)*B.';
  out={f,f.combined,f.p,f.covariance};
 case 'model'
  [x,F]=model(varargin{:});out={x,F};
 case 'measurement'
  [z,H]=measurement(varargin{:});out={z,H};
 case 'embed'
  [x,B]=embed(varargin{:});out={x,B};
 otherwise,error('lbs:SixCommand','Unknown six-state command');
end
end

function [x,F,B]=model(x,m,g,cfg)
o=imm_ekf('model',x(3:6),m,cfg);[x,B]=embed(o{1},g,cfg);
F=B*[zeros(4,2),o{2}];
end

function [x,B]=embed(u,g,cfg)
r=u(1:2)-g(1:2)';h=cfg.hUE-g(3);rho2=max(r.'*r,1e-8);rho=sqrt(rho2);d2=rho2+h^2;
x=[atan2(r(2),r(1));atan2(h,rho);u];
D=[-r(2)/rho2,r(1)/rho2;-h*r(1)/(d2*rho),-h*r(2)/(d2*rho)];
B=[D,zeros(2);eye(4)];
end

function [z,H]=measurement(x,g,cfg)
r=x(3:4)-g(1:2)';h=cfg.hUE-g(3);d=sqrt(max(r.'*r+h^2,1e-8));v=x(5:6);n=v.'*r;
z=[x(1);x(2);d;-n/d];
H=[1 0 0 0 0 0;0 1 0 0 0 0;0 0 r.'/d 0 0;0 0 (-v/d+n*r/d^3).' -r.'/d];
end

function [x,P]=fuse(X,C,p,g,cfg)
u=X(3:6,:)*p;P4=zeros(4);
for m=1:3,e=X(3:6,m)-u;P4=P4+p(m)*(C(3:6,3:6,m)+e*e.');end
[x,B]=embed(u,g,cfg);P=B*P4*B.';
end

function a=wrap(a)
a=atan2(sin(a),cos(a));
end
