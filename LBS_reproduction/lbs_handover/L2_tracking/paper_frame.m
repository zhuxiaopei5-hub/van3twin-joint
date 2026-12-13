function out=paper_frame(cmd,varargin)
%PAPER_FRAME Causal local-axis convention for the restricted printed models.
% This convention is a reconstruction assumption, not stated by the paper.
% Heading comes exclusively from noisy polar-position history. A reflection
% of the transverse axis also exchanges the physical left/right labels.
switch cmd
 case 'init'
  out=struct('ready',false,'Q',eye(2),'heading',NaN,'headingStd',inf, ...
   'times',[],'positions',zeros(2,0),'weights',zeros(2,2,0),'permutation',[1 2 3]);
 case 'step'
  [f,z,R,g,t,cfg,allow]=varargin{:};
  if f.ready,out=f;return;end
  ct=cos(z(1));st=sin(z(1));cp=cos(z(2));sp=sin(z(2));d=z(3);
  p=g(1:2)'+d*cp*[ct;st];
  J=[-d*cp*st -d*sp*ct cp*ct 0;d*cp*ct -d*sp*st cp*st 0];
  C=J*R*J.'+1e-8*eye(2);
  f.times(end+1)=t;f.positions(:,end+1)=p;f.weights(:,:,end+1)=C\eye(2);
  keep=f.times>=t-cfg.paper.frameWindow;
  f.times=f.times(keep);f.positions=f.positions(:,keep);f.weights=f.weights(:,:,keep);
  if ~allow || f.times(end)-f.times(1)<cfg.paper.frameWarmup,out=f;return;end
  tau=f.times-t;A=zeros(4);b=zeros(4,1);
  for k=1:numel(tau)
   H=[eye(2) tau(k)*eye(2)];W=f.weights(:,:,k);
   A=A+H.'*W*H;b=b+H.'*W*f.positions(:,k);
  end
  if rcond(A)<1e-12,out=f;return;end
  beta=A\b;covariance=A\eye(4);v=beta(3:4);speed=norm(v);
  if speed<cfg.paper.frameMinSpeed,out=f;return;end
  grad=[-v(2);v(1)]/speed^2;
  f.headingStd=sqrt(max(0,grad.'*covariance(3:4,3:4)*grad));
  if f.headingStd>cfg.paper.frameMaxHeadingStd,out=f;return;end
  u=v/speed;Q=[-u.';u(2) -u(1)];local=Q*(p-g(1:2)');
  if local(1)>=-cfg.paper.frameMinLongitudinal,out=f;return;end
  if local(2)<0,Q(2,:)=-Q(2,:);f.permutation=[1 3 2];end
  f.Q=Q;f.heading=atan2(v(2),v(1));f.ready=true;f.acquiredTime=t;
  out=f;
 case 'transform'
  [f,z,R]=varargin{:};unit=f.Q*[cos(z(1));sin(z(1))];
  z(1)=atan2(unit(2),unit(1));J=diag([det(f.Q) 1 1 1]);
  out={z,J*R*J.'};
 otherwise,error('lbs:PaperFrameCommand','Unknown paper frame command');
end
end
