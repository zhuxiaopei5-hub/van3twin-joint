%TEST_CORE Deterministic regressions for timing, observability and filters.
root=fileparts(fileparts(mfilename('fullpath')));
addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'),fullfile(root,'L3_link'),fullfile(root,'improvements'));
cfg=lbs_config();sc=build_scenario(cfg);
sc.nG=2;sc.gNB=[0 0 cfg.hUE;100 0 cfg.hUE];sc.gNBpsi=[0;pi];
geo=fixtureGeo(cfg,sc,12);
phy.snr_dB=[-100;100];phy.ber=[0;0];phy.bler=[0;0];phy.tbs=1000;

% An interruption wholly inside a 20ms block still consumes exact airtime.
cfg.T_prepComm=.001;geo.TintComm(:)=.010;
r=simulate_route(geo,sc,cfg,phy,'A3',0,3,true);
assert(r.nHO==1 && abs(r.Tint-.010)<1e-12);
assert(abs(sum(r.rec.segments(r.rec.segments(:,3)==0,2)-r.rec.segments(r.rec.segments(:,3)==0,1))-.010)<1e-12);
expected=(.7/cfg.slot)*phy.tbs/1e6*(1-cfg.ssbSweepOverhead)*(1-.010/geo.T);
assert(abs(r.thr-expected)<1e-10);
fprintf('PASS short-interruption airtime and goodput\n');

% An unfinished handover contributes only the overlap with the run horizon.
last=geo;last.rsrp_cb(2,2:end)=0;last.rsrp_cb(1,:)=10;
last.rsrp_cb(2,end)=20;last.TintComm(:)=.040;
r=simulate_route(last,sc,cfg,phy,'A3',0,3,true);
assert(r.nHO==0 && r.nTriggered==1 && abs(r.Tint-.019)<1e-12);
fprintf('PASS horizon clipping and completed-handover count\n');

% The second sample arrives at 1.25ms, and may only trigger at that time.
geo.pos(:)=0;geo.pos(1,:,:)=80;geo.vel(:)=0;
geo.TintIsac(:)=.016;
r=simulate_route(geo,sc,cfg,phy,'DIST',2,0,true);
assert(abs(r.events(1,1)-cfg.measOffsets(2))<1e-12);
assert(abs(r.Tint-sum(r.interruptionIntervals(:,2)-r.interruptionIntervals(:,1)))<1e-12);
fprintf('PASS within-block observation timestamps\n');

% Readiness probes become available after delivery and consume airtime.
r=simulate_route_improved(geo,sc,cfg,phy,'DIST_RG',1,0,true);
assert(~isempty(r.probeEvents) && ~isempty(r.events));
assert(r.events(1,1)>=r.probeEvents(1,2)-1e-12);
assert(abs(r.probeEvents(1,2)-r.probeEvents(1,1)-cfg.probe.delay)<1e-12);
assert(abs(r.probeTime-cfg.probe.duration)<1e-12);
fprintf('PASS delayed probe observations and resource accounting\n');


% Altering a later observation cannot alter an earlier state or radio sample.
future=geo;future.pos(1,2,1)=10;
a=simulate_route(geo,sc,cfg,phy,'DIST',4,0,true);
b=simulate_route(future,sc,cfg,phy,'DIST',4,0,true);
assert(isequaln(a.rec.estimatedPosition(:,1),b.rec.estimatedPosition(:,1)));
assert(isequaln(a.rec.snr(1),b.rec.snr(1)));
fprintf('PASS no future-observation use\n');

% Correct IMM mixing uses immutable old states for all models.
imm=imm_ekf('init',[10;20;5;2],eye(4),cfg);
imm.x=[10 15 -5;20 -8 3;5 8 -3;2 -5 4];
imm.P=cat(3,eye(4),2*eye(4),3*eye(4));imm.p=[.6;.3;.1];
reference=imm;c=cfg.imm.Pi.'*imm.p;
for m=1:3
    weights=cfg.imm.Pi(:,m).*imm.p/c(m);center=imm.x*weights;P=zeros(4);
    for j=1:3
        difference=imm.x(:,j)-center;
        P=P+weights(j)*(imm.P(:,:,j)+difference*difference.');
    end
    reference.x(:,m)=center;reference.P(:,:,m)=P;
end
mixCfg=cfg;mixCfg.imm.mixing=true;
z=[atan2(20,10);-.2;23;-4];R=diag([.01 .01 1 .25]);
a=imm_ekf('step',imm,z,R,[0 0 8],mixCfg,true);
b=imm_ekf('step',reference,z,R,[0 0 8],cfg,true);
assert(max(abs(a{1}.x(:)-b{1}.x(:)))<1e-10);
assert(max(abs(a{1}.P(:)-b{1}.P(:)))<1e-10);
fprintf('PASS simultaneous IMM mixing\n');

% Markov evolution depends on elapsed time, including irregular observation gaps.
aCfg=cfg;aCfg.dT=.00125;A=imm_transition(aCfg);
bCfg=cfg;bCfg.dT=.01875;B=imm_transition(bCfg);
assert(norm(A*B-cfg.imm.Pi,'fro')<1e-12);
fprintf('PASS elapsed-time Markov transition scaling\n');


% Measurement noise scale and the covariance supplied to filters agree.
rng(1);geo.measNoise=randn(size(geo.measNoise));
[~,R0]=radar_observation(geo,1,1,sc.gNB(1,:),cfg);
matched=apply_dynamic_blockage(geo,606,20,2.5);
[~,R1]=radar_observation(matched,1,1,sc.gNB(1,:),cfg);
assert(norm(R1-6.25*R0,'fro')<1e-12);
mismatched=apply_dynamic_blockage(geo,606,20,2.5,'mismatched');
[~,R2]=radar_observation(mismatched,1,1,sc.gNB(1,:),cfg);
assert(norm(R2-R0,'fro')<1e-12);
fprintf('PASS matched and explicitly mismatched covariance modes\n');

% Cartesian model and measurement Jacobians against finite differences.
x=[-100;-25;8;2];jacobianError=0;
for m=1:3
    out=imm_ekf('model',x,m,cfg);
    J=finiteJacobian(@(v)cartesianMotion(v,m,cfg),x);
    jacobianError=max(jacobianError,max(abs(out{2}(:)-J(:))));
end
out=imm_ekf('measurement',x,[0 0 8],cfg);
J=finiteJacobian(@(v)cartesianMeasurement(v,cfg),x);
assert(jacobianError<1e-5 && max(abs(out{2}(:)-J(:)))<1e-5);
fprintf('PASS Cartesian model and observation Jacobians\n');

% Literal paper equations and their exact Jacobians in the stated geometry.
x=[atan2(-25,-100);-.1;-100;-25;8;2];paperError=0;
for m=1:3
    out=paper_imm_ekf('model',x,m,cfg);
    J=finiteJacobian(@(v)paperMotion(v,m,cfg),x);
    paperError=max(paperError,max(abs(out{2}(:)-J(:))));
end
out=paper_imm_ekf('model',x,1,cfg);
assert(abs(out{1}(3)-(x(3)+x(5)*cfg.dT/cos(x(1))^2))<1e-12);
out=paper_imm_ekf('model',x,2,cfg);
assert(abs(out{1}(4)-(x(4)-x(6)*cfg.dT))<1e-12);
assert(paperError<1e-5);
failed=false;
try
    singular=x;singular(1)=pi/2;paper_imm_ekf('model',singular,1,cfg);
catch e
    failed=strcmp(e.identifier,'lbs:PaperModelSingularity');
end
assert(failed);
z=[atan2(-25,-100);-.1;105;-4];R=diag([1e-4 1e-4 .09 .04]);
f=paper_imm_ekf('init',z,R,cfg);
for k=1:100
    out=paper_imm_ekf('step',f,z,R,cfg,true);f=out{1};
    assert(all(isfinite(f.x(:))) && abs(sum(f.p)-1)<1e-12);
    for m=1:3
        assert(min(eig((f.P(:,:,m)+f.P(:,:,m).')/2))>-1e-9);
    end
end
fprintf('PASS literal paper model, singularity detection and stable updates\n');

% Identical available observations yield identical decisions even if the
% unobservable component of initial true velocity is changed.
cfg=lbs_config();cfg.Tsim=2;sc=build_scenario(cfg);
geo=precompute_route(sc,cfg,6,106);
[~,s]=max(geo.rsrp_cb(:,1));
rel=geo.pos(:,1,1)-sc.gNB(s,1:2)';tangent=[-rel(2);rel(1)]/norm(rel);
changed=geo;changed.vel(:,1,1)=geo.vel(:,1,1)+20*tangent;
S=load(fullfile(root,'results','L3_phy_lut.mat'));phy=S.phy;
for algo={'PROB','CRLBS'}
    a=simulate_route_improved(geo,sc,cfg,phy,algo{1},16,0,true);
    b=simulate_route_improved(changed,sc,cfg,phy,algo{1},16,0,true);
    assert(max(abs(a.rec.observations(:)-b.rec.observations(:)))<1e-10);
    mask=isfinite(a.rec.snr)&isfinite(b.rec.snr);
    assert(max(abs(a.rec.snr(mask)-b.rec.snr(mask)))<1e-8);
    assert(isequaln(a.events,b.events));
end
fprintf('PASS real-state isolation for baseline and improvement\n');
fprintf('ALL_CORE_TESTS_PASSED\n');

function geo=fixtureGeo(cfg,sc,nb)
geo.nb=nb;geo.Ni=cfg.nMeasPerBlock;geo.T=nb*cfg.dT;geo.measOffsets=cfg.measOffsets;
geo.pos=zeros(2,geo.Ni,nb);geo.pos(1,:,:)=10;geo.vel=zeros(2,geo.Ni,nb);
geo.measNoise=zeros(4,geo.Ni,nb);geo.rsrpNoise=zeros(sc.nG,nb);
geo.rsrp_cb=zeros(sc.nG,nb);geo.rsrp_cb(1,1)=10;geo.rsrp_cb(2,2:end)=10;
geo.shadow=zeros(sc.nG,nb);geo.snr_cb=20*ones(sc.nG,nb);
geo.h_snr=complex(ones(prod(cfg.NgNB),sc.nG,nb));geo.los=true(sc.nG,nb);
geo.TintComm=.040*ones(1,64);geo.TintIsac=.016*ones(1,64);
end
function J=finiteJacobian(fun,x)
J=zeros(numel(fun(x)),numel(x));
for k=1:numel(x)
    step=1e-5*max(1,abs(x(k)));a=x;b=x;a(k)=a(k)+step;b(k)=b(k)-step;
    J(:,k)=(fun(a)-fun(b))/(2*step);
end
end
function x=cartesianMotion(v,m,cfg)
out=imm_ekf('model',v,m,cfg);x=out{1};
end
function z=cartesianMeasurement(v,cfg)
out=imm_ekf('measurement',v,[0 0 8],cfg);z=out{1};
end
function x=paperMotion(v,m,cfg)
out=paper_imm_ekf('model',v,m,cfg);x=out{1};
end
