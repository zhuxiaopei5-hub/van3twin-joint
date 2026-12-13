%TEST_PAPER_BLOCK Independent checks for printed equations and block algebra.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'L2_tracking'));
cfg=lbs_config();R=diag([1e-4 2e-4 .09 .04]);z=[2.8;-.05;100;-8];
f=paper_imm_ekf('init',z,R,cfg);f.p=[.55;.3;.15];
f.x=f.x+[.002 -.003 .001;0 0 0;-.1 .2 .05;.2 -.1 .1;-.1 .3 -.2; .2 -.1 .3];
f.combined=f.x*f.p;
zero=cfg;zero.dT=0;zeroBlock=paper_imm_ekf('begin',f,zero);
assert(isequal(zeroBlock.prediction,f.x) && isequal(zeroBlock.predictedCovariance,f.P));
Z=z+[.001 -.002 .002 -.001;0 .001 -.001 0;.1 -.2 .2 -.1;.1 -.1 .05 -.05];
b=paper_imm_ekf('begin',f,cfg);pred=b.prediction;cov=b.predictedCovariance;
expectedP=zeros(3,4);expectedX=zeros(6,4);expectedStates=zeros(6,3,4);expectedCov=zeros(6,6,3,4);
for i=1:4
    transformed=paper_imm_ekf('measurement',Z(:,i),R,cfg);z6=transformed{1};R6=transformed{2};
    logL=zeros(3,1);
    for m=1:3
        residual=z6-pred(:,m);residual(1)=atan2(sin(residual(1)),cos(residual(1)));
        S=cov(:,:,m)+R6;K=cov(:,:,m)/S;
        expectedStates(:,m,i)=pred(:,m)+K*residual;
        expectedCov(:,:,m,i)=(eye(6)-K)*cov(:,:,m)*(eye(6)-K).'+K*R6*K.';
        logL(m)=-.5*(residual.'/S*residual+log(det(S))+6*log(2*pi));
    end
    w=log(cfg.imm.Pi.'*f.p)+logL;w=exp(w-max(w));expectedP(:,i)=w/sum(w);
    expectedX(:,i)=expectedStates(:,:,i)*expectedP(:,i);
    out=paper_imm_ekf('observe',b,Z(:,i),R,true);b=out{1};
    assert(norm(out{3}-expectedP(:,i))<1e-9);
    assert(norm(b.prediction-pred,'fro')==0 && isequal(b.predictedCovariance,cov));
end
out=paper_imm_ekf('finish',b);
assert(norm(out{3}-mean(expectedP,2))<1e-9);
assert(norm(out{2}-mean(expectedX,2))<1e-8);
assert(norm(out{1}.x-mean(expectedStates,3),'fro')<1e-8);
assert(norm(out{1}.P(:)-reshape(mean(expectedCov,4),[],1))<1e-8);
assert(norm(out{2}-out{1}.x*out{3})>1e-8); % averaging and fusion do not commute
fprintf('PASS common prediction, per-sample Eq.(20), fused Eq.(21) and covariance closure\n');

% Completed block is invariant to sample order, unlike recursive updates.
a=paper_imm_ekf('block',f,Z,R,cfg,true);
c=paper_imm_ekf('block',f,Z(:,[4 2 1 3]),R,cfg,true);
assert(norm(a{1}.x-c{1}.x,'fro')<1e-10 && norm(a{3}-c{3})<1e-10);
assert(norm(a{2}-c{2})<1e-10);
f2=f;
for i=1:4,tmp=paper_imm_ekf('step',f2,Z(:,i),R,cfg,true);f2=tmp{1};end
assert(norm(f2.x-a{1}.x,'fro')>1e-4);
fprintf('PASS permutation invariance and distinction from sequential recursion\n');

% Prefix outputs cannot depend on later measurements. Partial blocks close
% using observed samples only, with no four-sample covariance division.
b=paper_imm_ekf('begin',f,cfg);o=paper_imm_ekf('observe',b,Z(:,1),R,true);b=o{1};first=o{2};
partial=paper_imm_ekf('finish',b);assert(norm(partial{2}-first)<1e-10);
assert(norm(partial{1}.P(:)-reshape(b.covariances(:,:,:,1),[],1))<1e-10);
o=paper_imm_ekf('observe',b,Z(:,2)+[.5;0;20;4],R,true);
assert(isequal(b.fused(:,1),first) && isequal(o{1}.fused(:,1),first));
empty=paper_imm_ekf('begin',f,cfg);failed=false;
try,paper_imm_ekf('finish',empty);catch e,failed=strcmp(e.identifier,'lbs:EmptyPaperBlock');end
assert(failed);fprintf('PASS causal prefixes, partial blocks and empty-block rejection\n');

% Frozen probability uses the previous block value, not within-block feedback.
b=paper_imm_ekf('begin',f,cfg);
for i=1:4,o=paper_imm_ekf('observe',b,Z(:,i),R,false);b=o{1};assert(isequal(o{3},f.p));end
out=paper_imm_ekf('finish',b);assert(norm(out{3}-f.p)<1e-15);
fprintf('PASS approaching-vehicle probability freeze\n');

% Analytic projected radial observation Jacobian against direct differences.
base=paper_imm_ekf('measurement',z,R,cfg);J=zeros(6,4);
for k=1:4
    h=1e-6;za=z;zb=z;za(k)=za(k)+h;zb(k)=zb(k)-h;
    oa=paper_imm_ekf('measurement',za,R,cfg);ob=paper_imm_ekf('measurement',zb,R,cfg);
    J(:,k)=(oa{1}-ob{1})/(2*h);
end
assert(norm(J-base{3},'fro')<1e-6);
assert(norm(base{2}-J*R*J.'-cfg.paper.covarianceFloor*eye(6),'fro')<1e-7);
fprintf('PASS projected radial measurement and correlated covariance\n');

% Both angle variants have checked Jacobians; the printed version remains default.
x=[atan2(25,-100);0;-100;25;-8;2];
for variant={'printed','minus_sign_diagnostic'}
    c=cfg;c.paper.angleVariant=variant{1};
    for m=1:3
        o=paper_imm_ekf('model',x,m,c);J=zeros(6);
        for k=1:6
            h=1e-6*max(1,abs(x(k)));xa=x;xb=x;xa(k)=xa(k)+h;xb(k)=xb(k)-h;
            oa=paper_imm_ekf('model',xa,m,c);ob=paper_imm_ekf('model',xb,m,c);J(:,k)=(oa{1}-ob{1})/(2*h);
        end
        assert(norm(J-o{2},'fro')<1e-5);
    end
end
assert(strcmp(cfg.paper.angleVariant,'printed'));
fprintf('PASS printed and sign-diagnostic model Jacobians\n');
fprintf('ALL_PAPER_BLOCK_TESTS_PASSED\n');

% Shared event engine uses the same block API and never reuses the seed as
% an observation. Acquiring at t=0 leaves three updates in the first block.
addpath(fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L3_link'));
sc.nG=2;sc.gNB=[0 0 8;2000 0 8];sc.gNBpsi=[pi;pi];
geo.nb=6;geo.Ni=4;geo.T=geo.nb*cfg.dT;geo.measOffsets=cfg.measOffsets;
geo.pos=repmat(reshape([-60;35],[2 1 1]),1,4,geo.nb);
geo.vel=repmat(reshape([-12;0],[2 1 1]),1,4,geo.nb);
geo.measNoise=zeros(4,4,geo.nb);geo.rsrpNoise=zeros(2,geo.nb);
geo.rsrp_cb=[20*ones(1,geo.nb);zeros(1,geo.nb)];geo.snr_cb=20*ones(2,geo.nb);
geo.h_snr=complex(ones(prod(cfg.NgNB),2,geo.nb));geo.los=true(2,geo.nb);
geo.TintComm=.04;geo.TintIsac=.016;
phy.snr_dB=[-100;100];phy.ber=[0;0];phy.bler=[0;0];phy.tbs=1000;
sim=simulate_route(geo,sc,cfg,phy,'PROB_PAPER',10000,0,true);
assert(sim.rec.paperBlockCount(1)==3 && all(sim.rec.paperBlockCount(2:end)==4));
z=sim.rec.observations(:,1);[~,R]=radar_observation(geo,1,1,sc.gNB(1,:),cfg);
f=paper_imm_ekf('init',z,R,cfg);
for l=1:geo.nb
    c=cfg;if l==1,c.dT=0;end
    b=paper_imm_ekf('begin',f,c);
    for i=1:4
        if l==1 && i==1,continue;end
        o=paper_imm_ekf('observe',b,sim.rec.observations(:,(l-1)*4+i),R,true);b=o{1};
        assert(norm(o{3}-sim.rec.p(:,(l-1)*4+i))<1e-12);
    end
    o=paper_imm_ekf('finish',b);f=o{1};
    assert(norm(o{2}-sim.rec.paperBlockX(:,l))<1e-12);
end
fprintf('PASS event-engine common-prior blocks and acquisition without seed reuse\n');
fprintf('ALL_PAPER_ALIGNMENT_TESTS_PASSED\n');

% A handover that interrupts the observation burst commits its actual prefix.
c=cfg;c.T_prepISAC=.0005;sc.gNB(2,:)=[-100 60 8];
geo.nb=1;geo.T=c.dT;geo.pos=geo.pos(:,:,1);geo.vel=geo.vel(:,:,1);
geo.measNoise=geo.measNoise(:,:,1);geo.rsrpNoise=geo.rsrpNoise(:,1);
geo.rsrp_cb=geo.rsrp_cb(:,1);geo.snr_cb=geo.snr_cb(:,1);
geo.h_snr=geo.h_snr(:,:,1);geo.los=geo.los(:,1);geo.TintIsac=.04;
sim=simulate_route(geo,sc,c,phy,'PROB_PAPER',2,0,true);
assert(sim.nTriggered==1 && sim.nHO==0 && sim.rec.paperBlockCount(1)==1);
assert(numel(sim.rec.paperBlocks)==1 && sim.rec.paperBlocks(1).count==1);
fprintf('PASS interruption commits only actually observed block prefix\n');

% Offline inference does not inspect truth/label fields, and later data cannot
% change an earlier posterior. Scoring alone uses the hidden trajectory.
s=struct('speed',12,'radius',12,'preTime',2,'postTime',.75,'distance',60,'lateral',35,'height',-6.5,'label',2);
data=paper_maneuver_case(cfg,s,9001);a=paper_track_case(data,cfg);
changed=data;changed.position(:)=1e9;changed.velocity(:)=-1e9;changed.scenario.label=3;
changed.Z(:,:,end)=changed.Z(:,:,end)+[.01;0;2;.2];b=paper_track_case(changed,cfg);
assert(isequal(a.p(:,:,1:end-1),b.p(:,:,1:end-1)));
assert(isequal(a.x(:,:,1:end-1),b.x(:,:,1:end-1)));
fprintf('PASS recognition truth isolation and causal prefixes\n');
fprintf('ALL_PAPER_ALIGNMENT_INTEGRATION_TESTS_PASSED\n');
