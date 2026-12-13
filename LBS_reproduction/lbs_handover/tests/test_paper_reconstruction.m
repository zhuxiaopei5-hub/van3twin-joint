%TEST_PAPER_RECONSTRUCTION Local-frame causality, labels, beams and timing.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'common'), ...
 fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_repro_config();
s=struct('speed',12,'radius',13,'distance',70,'lateral',40,'height',-6.5, ...
 'preTime',2,'postTime',.75,'label',2,'rotation',0,'translation',[23;-41],'noiseScale',1);
d=global_maneuver_case(cfg,s,91001);a=paper_local_track_case(d,cfg);
assert(any(a.ready,'all') && all(isfinite(a.p),'all'));
for angle=[.7 1.9 -2.1]
 rotated=d;rotated.Z(1,:,:)=atan2(sin(d.Z(1,:,:)+angle),cos(d.Z(1,:,:)+angle));
 rotated.initialObservation(1)=atan2(sin(d.initialObservation(1)+angle),cos(d.initialObservation(1)+angle));
 b=paper_local_track_case(rotated,cfg);
 assert(max(abs(a.p-b.p),[],'all')<1e-7);
 assert(isequal(a.ready,b.ready) && isequal(a.update,b.update));
end
reflected=d;reflected.Z(1,:,:)=-d.Z(1,:,:);reflected.initialObservation(1)=-d.initialObservation(1);
b=paper_local_track_case(reflected,cfg);
assert(max(abs(a.p-b.p([1 3 2],:,:)),[],'all')<1e-7);
fprintf('PASS causal frame rotation and reflection with physical left/right exchange\n');

poison=d;poison.position(:)=1e12;poison.velocity(:)=-1e12;poison.scenario.label=3;
poison.Z(:,:,end)=poison.Z(:,:,end)+[.01;0;2;.2];b=paper_local_track_case(poison,cfg);
assert(isequal(a.p(:,:,1:end-1),b.p(:,:,1:end-1)));
assert(isequal(a.position(:,:,1:end-1),b.position(:,:,1:end-1)));
fprintf('PASS original local-frame truth isolation and causal prefixes\n');

% Fixed covariance is an explicit selectable assumption, never a silently
% changing function of the current noisy measurement within one block.
z=[2.8;-.05;90;-8];R=diag([1e-4 2e-4 .09 .04]);fixed=cfg;fixed.paper.covarianceTime='frozen_initial';
f=paper_imm_ekf('init',z,R,fixed);
block=paper_imm_ekf('begin',f,fixed);one=paper_imm_ekf('observe',block,z,R,true);
two=paper_imm_ekf('observe',block,z,R*3,true);
assert(isequal(one{2},two{2}) && isequal(one{3},two{3}));
fprintf('PASS explicitly fixed block measurement covariance\n');

% Beam prediction uses Eq.(9)'s angular state; projected radial components
% are not interpreted as physical Cartesian velocity.
tracker=paper_route_tracker('init',cfg);tracker.originalActive=true;tracker.time=0;
tracker.frame.Q=eye(2);tracker.x=[2.8;-.05;-90;32;-8;2];tracker.p=[1;0;0];
beam=paper_route_tracker('beam',tracker,[0 0 8],.01,cfg);
c=cfg;c.dT=.01;o=paper_imm_ekf('model',tracker.x,1,c);
assert(abs(atan2(sin(beam(1)-o{1}(1)),cos(beam(1)-o{1}(1))))<1e-12);
fprintf('PASS beam prediction uses printed angular dynamics\n');

% The text and Algorithm 2 disagree about reset operations: exercise both
% interpretations on an alternating dominant-model sequence.
for convention={'consecutive_text','cumulative_algorithm'}
 f=paper_ptc('init');trigger=0;
 for m=[2 3 2],p=zeros(3,1);p(m)=1;o=paper_ptc('step',f,p,2,true,2,convention{1});f=o{1};trigger=o{2};end
 assert((trigger>0)==strcmp(convention{1},'cumulative_algorithm'));
end
fprintf('PASS explicit consecutive and cumulative PTC interpretations\n');

% A sub-block interruption consumes exact airtime and commits only observed
% samples. First acquired measurement seeds, and is not used twice by EKF.
c=cfg;c.T_prepISAC=.0005;sc.nG=2;sc.gNB=[0 0 8;-180 25 8];sc.gNBpsi=[pi;0];
geo.nb=36;geo.Ni=4;geo.T=geo.nb*c.dT;geo.measOffsets=c.measOffsets;
geo.pos=zeros(2,4,geo.nb);geo.vel=repmat(reshape([-12;0],[2 1 1]),1,4,geo.nb);
for l=1:geo.nb,for i=1:4,t=(l-1)*c.dT+c.measOffsets(i);geo.pos(:,i,l)=[-105-12*t;25];end,end
geo.measNoise=zeros(4,4,geo.nb);geo.rsrp_cb=[20*ones(1,geo.nb);zeros(1,geo.nb)];
geo.rsrpNoise=zeros(2,geo.nb);geo.snr_cb=20*ones(2,geo.nb);
geo.h_snr=complex(ones(prod(c.NgNB),2,geo.nb));geo.los=true(2,geo.nb);geo.TintIsac=.010;
phy.snr_dB=[-100;100];phy.ber=[0;0];phy.bler=[0;0];phy.tbs=1000;
r=simulate_paper_handover(geo,sc,c,phy,2,true);
assert(r.nHO==1 && abs(r.Tint-.010)<1e-12 && abs(r.connectedTime+r.Tint-r.T)<1e-12);
assert(any(r.rec.paperBlocks(:,2)==1));
assert(all(r.rec.paperBlocks(:,2)<=4));
expected=(.7/c.slot)*phy.tbs/1e6*(1-.010/geo.T);assert(abs(r.thr-expected)<1e-10);
fprintf('PASS original-route event timing, partial blocks and airtime accounting\n');
fprintf('ALL_PAPER_RECONSTRUCTION_TESTS_PASSED\n');
