function out = paper_imm_ekf(cmd,varargin)
%PAPER_IMM_EKF Six-state reference, Eqs.(9)-(21), arXiv:2511.05195v1.
% [theta,phi,dx,dy,vx,vy] uses the paper's projected RADIAL velocity,
% not the full Cartesian vehicle velocity. Printed equations are default.
% begin/observe/finish preserve a common prediction for all four samples.
% Per-model state/covariance arithmetic means close unspecified recursion
% details; see PAPER_ALIGNMENT.md. No classical IMM interaction is added.
switch cmd
    case 'measurement'
        [z,R,J]=transformMeasurement(varargin{1},varargin{2},optionCfg(varargin,3));
        out={z,R,J};
    case 'model'
        [x,G]=motion(varargin{1},varargin{2},varargin{3});out={x,G};
    case 'init'
        cfg=varargin{3};[z,R]=transformMeasurement(varargin{1},varargin{2},cfg);
        out.x=repmat(z,1,3);out.P=repmat(R+diag(cfg.paper.initialStd.^2),1,1,3);
        out.p=cfg.imm.p0(:);out.combined=z;
        out.fixedMeasurementCovariance=R;
    case 'begin'
        out=beginBlock(varargin{1},varargin{2});
    case 'observe'
        [b,z,R,update]=varargin{:};
        [z6,R6]=transformMeasurement(z,R,b.cfg);
        [b,x,p,detail]=observeBlock(b,z6,R6,update);out={b,x,p,detail};
    case 'finish'
        [f,x,detail]=finishBlock(varargin{1});out={f,x,f.p,detail};
    case {'step','block'}
        [f,Z,R,cfg,update]=varargin{:};
        assert(size(Z,1)==4,'Expected four polar measurements per column');
        b=beginBlock(f,cfg);N=size(Z,2);X=zeros(6,N);P=zeros(3,N);
        for i=1:N
            Ri=R(:,:,min(i,size(R,3)));ui=update(min(i,numel(update)));
            [z6,R6]=transformMeasurement(Z(:,i),Ri,cfg);
            [b,X(:,i),P(:,i)]=observeBlock(b,z6,R6,ui);
        end
        [f,x,detail]=finishBlock(b);out={f,x,f.p,detail,X,P};
    case 'step_state'
        [f,z,R,cfg,update]=varargin{:};b=beginBlock(f,cfg);
        [b,~,~]=observeBlock(b,z,R,update);
        [f,x,detail]=finishBlock(b);out={f,x,f.p,detail};
    otherwise
        error('lbs:PaperCommand','Unknown paper-reference command');
end
end

function cfg=optionCfg(args,index)
cfg=struct();if numel(args)>=index,cfg=args{index};end
end

function value=setting(cfg,name,default)
value=default;
if isfield(cfg,'paper') && isfield(cfg.paper,name),value=cfg.paper.(name);end
end

function b=beginBlock(f,cfg)
assert(~cfg.imm.mixing,'lbs:PaperMixing','Printed recursion has no interaction/mixing step');
b.cfg=cfg;b.previous=f;b.count=0;
b.prior=imm_transition(cfg).'*f.p; % Eq.(20): once per block
source=f;
interaction=setting(cfg,'interaction','none');
assert(ismember(interaction,{'none','standard'}),'Unknown interaction convention');
if strcmp(interaction,'standard')
    Pi=imm_transition(cfg);
    for m=1:3
        if b.prior(m)>realmin
            weights=Pi(:,m).*f.p/b.prior(m);
        else,weights=zeros(3,1);weights(m)=1;end
        center=f.x*weights;center(1)=angleMean(f.x(1,:),weights,f.x(1,m));P=zeros(6);
        for j=1:3
            error=f.x(:,j)-center;error(1)=wrap(error(1));
            P=P+weights(j)*(f.P(:,:,j)+error*error.');
        end
        source.x(:,m)=center;source.P(:,:,m)=P;
    end
end
b.prediction=zeros(6,3);b.predictedCovariance=zeros(6,6,3);
for m=1:3
    if cfg.dT==0
        xp=source.x(:,m);G=eye(6); % acquisition has no elapsed prediction interval
    else
        [xp,G]=motion(source.x(:,m),m,cfg);
    end
    Q=diag(cfg.paper.processStd.^2)*(cfg.dT/cfg.tracking.referencePeriod);
    b.prediction(:,m)=xp;
    b.predictedCovariance(:,:,m)=G*source.P(:,:,m)*G.'+Q;
end
b.states=zeros(6,3,0);b.covariances=zeros(6,6,3,0);
b.probabilities=zeros(3,0);b.fused=zeros(6,0);
b.logLikelihood=zeros(3,0);b.updates=false(1,0);
end

function [b,x,p,detail]=observeBlock(b,z,R,update)
assert(numel(z)==6 && all(size(R)==[6 6]),'Invalid six-state observation');
covarianceTime=setting(b.cfg,'covarianceTime','observation');
assert(ismember(covarianceTime,{'observation','frozen_initial'}),'Unknown covariance convention');
if strcmp(covarianceTime,'frozen_initial'),R=b.previous.fixedMeasurementCovariance;end
N=b.count+1;states=zeros(6,3);covariances=zeros(6,6,3);logL=zeros(3,1);
for m=1:3
    xp=b.prediction(:,m);P=b.predictedCovariance(:,:,m);
    residual=z-xp;residual(1)=wrap(residual(1));
    S=(P+R);S=(S+S.')/2;gain=P/S;
    states(:,m)=xp+gain*residual;states(1,m)=wrap(states(1,m));
    A=eye(6)-gain;
    covariances(:,:,m)=A*P*A.'+gain*R*gain.'; % Joseph form of Eq.(18)
    C=chol(S,'lower');
    logL(m)=-0.5*norm(C\residual)^2-sum(log(diag(C)))-3*log(2*pi);
end
if update
    logWeight=log(max(b.prior,realmin))+logL;
    p=exp(logWeight-max(logWeight));p=p/sum(p);
else
    p=b.previous.p; % Sec.4.3/Fig.5: probability frozen when approaching
end
x=states*p;x(1)=angleMean(states(1,:),p,b.previous.combined(1));
b.count=N;b.states(:,:,N)=states;b.covariances(:,:,:,N)=covariances;
b.probabilities(:,N)=p;b.fused(:,N)=x;b.logLikelihood(:,N)=logL;b.updates(N)=update;
detail.modelStates=states;detail.modelCovariances=covariances;
detail.logLikelihood=logL;detail.prior=b.prior;
end

function [f,x,detail]=finishBlock(b)
assert(b.count>0,'lbs:EmptyPaperBlock','Cannot finish an empty measurement block');
f=b.previous;
for m=1:3
    f.x(:,m)=mean(b.states(:,m,:),3);
    a=reshape(b.states(1,m,:),1,[]);
    f.x(1,m)=angleMean(a,ones(b.count,1)/b.count,b.previous.x(1,m));
    f.P(:,:,m)=mean(b.covariances(:,:,m,:),4);
    f.P(:,:,m)=(f.P(:,:,m)+f.P(:,:,m).')/2;
end
f.p=mean(b.probabilities,2);f.p=f.p/sum(f.p);
x=mean(b.fused,2); % Eq.(21): mean of per-sample probability-weighted states
x(1)=angleMean(b.fused(1,:),ones(b.count,1)/b.count,b.previous.combined(1));
f.combined=x;
carry=setting(b.cfg,'stateCarry','per_model');
assert(ismember(carry,{'per_model','fused'}),'Unknown state carry convention');
if strcmp(carry,'fused'),f.x=repmat(x,1,3);end
detail.count=b.count;detail.prediction=b.prediction;
detail.predictedCovariance=b.predictedCovariance;detail.prior=b.prior;
detail.sampleStates=b.states;detail.sampleProbabilities=b.probabilities;
detail.sampleFused=b.fused;detail.logLikelihood=b.logLikelihood;detail.updates=b.updates;
end

function a=angleMean(values,weights,reference)
% Arithmetic average on a common angle branch; equals the paper's ordinary
% mean when no sample crosses the -pi/pi boundary.
a=wrap(reference+wrap(values-reference)*weights);
end

function a=wrap(a)
a=atan2(sin(a),cos(a));
end

function [next,G]=motion(x,m,cfg)
T=cfg.dT;theta=x(1);dx=x(3);dy=x(4);vx=x(5);vy=x(6);
variant=setting(cfg,'angleVariant','printed');
assert(ismember(variant,{'printed','minus_sign_diagnostic'}),'Unknown angle variant');
G=eye(6);next=x;
if m==1
    c=cos(theta);s=sin(theta);projection=dx*c+dy*s;
    if abs(c)<1e-4 || abs(projection)<1e-4
        error('lbs:PaperModelSingularity','Equation (9) is singular in this geometry');
    end
    signTheta=1;if strcmp(variant,'minus_sign_diagnostic'),signTheta=-1;end
    denominator=c^2*projection;
    next(1)=theta+signTheta*vx*T*s/denominator;
    next(3)=dx+vx*T/c^2;
    derivative=-2*c*s*projection+c^2*(-dx*s+dy*c);
    G(1,1)=1+signTheta*vx*T*(c*denominator-s*derivative)/denominator^2;
    G(1,3)=-signTheta*vx*T*s*c^3/denominator^2;
    G(1,4)=-signTheta*vx*T*s*c^2*s/denominator^2;
    G(1,5)=signTheta*T*s/denominator;
    G(3,1)=2*vx*T*s/c^3;G(3,5)=T/c^2;
else
    direction=-1;if m==3,direction=1;end % printed minus=left, plus=right
    xx=dx+vx*T;yy=dy+direction*vy*T;
    if xx>=-1e-4
        error('lbs:PaperModelDomain','Equation (10) requires the negative-x half-plane');
    end
    radius2=xx^2+yy^2;
    next(1)=pi+atan(yy/xx);next(3)=xx;next(4)=yy;
    G(1,:)=0;G(1,3)=-yy/radius2;G(1,4)=xx/radius2;
    G(1,5)=-yy*T/radius2;G(1,6)=xx*direction*T/radius2;
    G(3,5)=T;G(4,6)=direction*T;
end
next(1)=wrap(next(1));
end

function [z6,R6,J]=transformMeasurement(z,R,cfg)
theta=z(1);phi=z(2);d=z(3);v=z(4);
c=cos(phi);s=sin(phi);ct=cos(theta);st=sin(theta);
z6=[theta;phi;d*c*ct;d*c*st;-v*c*ct;-v*c*st];
J=[1 0 0 0;0 1 0 0; ...
    -d*c*st -d*s*ct c*ct 0; ...
     d*c*ct -d*s*st c*st 0; ...
     v*c*st v*s*ct 0 -c*ct; ...
    -v*c*ct v*s*st 0 -c*st];
R6=J*R*J.';
mode=setting(cfg,'measurementCovariance','propagated');
if strcmp(mode,'diagonal'),R6=diag(diag(R6));
else,assert(strcmp(mode,'propagated'),'Unknown measurement covariance assumption');end
R6=R6+setting(cfg,'covarianceFloor',1e-9)*eye(6);
end
