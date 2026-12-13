%TEST_TARGET_POLICY Recovery, direction evidence and observation isolation.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'common'), ...
 fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_target_config();R=diag([1e-6 1e-6 .01 .01]);

% Nearest direction-aligned station replaces the old preferred-distance score
% and excludes a station 31m off the intended direction.
c=paper_target_config('aligned_only');G=[-7 -67 8;133 81 20;70 57 8];p=[0;50];
z=observation(p,[0;12],G(1,:),c);tr=paper_route_tracker('init',c);
o=paper_route_tracker('step',tr,z,R,G(1,:),0,1,1,c);tr=o{1};tr.position=p;
tr.frame.ready=true;tr.frame.heading=pi/2;tr.frame.headingStd=0;
f=paper_target_policy('init',3);o=paper_target_policy('step',f,z,R,G(1,:),G,1,0,1,tr,[.01;.01;.98],true,true,1,c);
assert(o{2}==3 && o{3}.reason==1);
fprintf('PASS closest directional target rejects off-corridor station\n');

% Approaching a bad source freezes IMM probabilities, but Algorithm 1 can
% still escape after exactly K actual observations, without any SNR oracle.
sc.nG=2;sc.gNB=[100 0 8;0 0 8];sc.gNBpsi=[pi;0];
geo.nb=8;geo.Ni=4;geo.T=geo.nb*cfg.dT;geo.measOffsets=cfg.measOffsets;
geo.pos=zeros(2,4,geo.nb);geo.vel=repmat(reshape([12;0],[2 1 1]),1,4,geo.nb);
for l=1:geo.nb,for i=1:4,t=(l-1)*cfg.dT+cfg.measOffsets(i);geo.pos(:,i,l)=[10+12*t;0];end,end
geo.measNoise=zeros(4,4,geo.nb);geo.rsrpNoise=zeros(2,geo.nb);
geo.rsrp_cb=[20*ones(1,geo.nb);zeros(1,geo.nb)];geo.snr_cb=20*ones(2,geo.nb);
geo.h_snr=complex(ones(prod(cfg.NgNB),2,geo.nb));geo.los=true(2,geo.nb);geo.TintIsac=.010;
phy.snr_dB=[-100;100];phy.ber=[0;0];phy.bler=[0;0];phy.tbs=1000;
c=cfg;c.T_prepISAC=.0005;r=simulate_paper_handover_target(geo,sc,c,phy,2,true);
assert(r.nHO==1 && r.eventReasons(1)==2 && abs(r.events(1,1)-cfg.measOffsets(2))<1e-12);
assert(~any(r.rec.upd) && abs(r.Tint-.010)<1e-12);
assert(abs(r.connectedTime+r.Tint-r.T)<1e-12);
fprintf('PASS recovery while approaching, observed-count timing and exact airtime\n');

% Both policies see identical radar observations; changing only subsequent
% channel quality cannot change their targets or handover timestamps.
changed=geo;changed.h_snr(:,:,2:end)=changed.h_snr(:,:,2:end)*1e-3;
a=simulate_paper_handover_target(changed,sc,c,phy,2,true);
assert(isequaln(a.events,r.events) && isequaln(a.eventReasons,r.eventReasons));
future=geo;future.pos(1,2,1)=40;b=simulate_paper_handover_target(future,sc,c,phy,2,true);
assert(isequaln(b.rec.estimatedPosition(:,1),r.rec.estimatedPosition(:,1)));
fprintf('PASS no channel oracle and no future-observation use\n');

% A strongly wrong raw IMM posterior alone cannot cause an inferred turn on
% a straight path. All inputs below are synthetic observations, not truth
% fields exposed to policy code.
G=[0 0 8;-400 7 8;-80 -400 8;-80 400 8];f=paper_target_policy('init',4);tr=paper_route_tracker('init',cfg);
for l=1:100,for i=1:4
 t=(l-1)*cfg.dT+cfg.measOffsets(i);pos=[-40-12*t;7];z=observation(pos,[-12;0],G(1,:),cfg);
 o=paper_route_tracker('step',tr,z,R,G(1,:),t,l,i,cfg);tr=o{1};
 o=paper_target_policy('step',f,z,R,G(1,:),G,1,t,l,tr,[.01;.01;.98],true,true,16,cfg);f=o{1};
 assert(o{2}==0 && ~o{3}.turnAccepted);
end,end
assert(f.ready);fprintf('PASS straight motion rejects a confident but inconsistent turn posterior\n');

% A closer cross-road cell must not undo a correct straight attachment. The
% direction-consistent next cell is allowed once its distance wins instead.
G=[75.6 133 22;133 81 20;212.8 147 8];f=paper_target_policy('init',3);tr=paper_route_tracker('init',cfg);chosen=0;
for l=1:150
 for i=1:4
  t=(l-1)*cfg.dT+cfg.measOffsets(i);pos=[120+12*t;140];z=observation(pos,[12;0],G(1,:),cfg);
  o=paper_route_tracker('step',tr,z,R,G(1,:),t,l,i,cfg);tr=o{1};
  o=paper_target_policy('step',f,z,R,G(1,:),G,1,t,l,tr,[.01;.01;.98],o{4},true,16,cfg);f=o{1};
  if o{2}>0,chosen=o{2};break;end
 end
 if chosen>0,break;end
end
assert(chosen==3);fprintf('PASS recovery excludes a closer cross-road cell during stable straight motion\n');

% A turn's nearby outgoing station can be outside the straight-road lateral
% corridor while still inside its intended angular sector. Select it before
% a far station, but wait until the observed heading supports its bearing.
G=[0 0 8;65 60 8;100 200 8];pos=[100;0];z=observation(pos,[12;0],G(1,:),cfg);
tr=paper_route_tracker('init',cfg);o=paper_route_tracker('step',tr,z,R,G(1,:),0,1,1,cfg);tr=o{1};
tr.frame.ready=true;tr.frame.heading=0;tr.frame.headingStd=0;tr.position=pos;
f=paper_target_policy('init',3);f.ready=true;f.heading=deg2rad(20);f.headingStd=0;f.change=deg2rad(20);f.changeStd=0;f.fitBlock=1;
f.lastServing=1;f.turnFrameChecked=true;f.turnFrameValid=true;
o=paper_target_policy('step',f,z,R,G(1,:),G,1,0,1,tr,[.01;.98;.01],true,true,16,cfg);
assert(o{3}.directionTarget==2 && o{2}==0 && max(o{1}.ptc.counts)==0);
f=o{1};f.heading=deg2rad(55);f.fitBlock=2;
o=paper_target_policy('step',f,z,R,G(1,:),G,1,.02,2,tr,[.01;.98;.01],true,true,1,cfg);
assert(o{2}==2 && o{3}.reason==1);
fprintf('PASS turn target uses nearest sector station and current-bearing support\n');

% A serving change inside an existing corner must not treat a newly fitted
% partial-turn frame as another straight entry and extrapolate an extra 90
% degrees toward a distant station. Geometric recovery is still enabled.
G=[207.9 196.1 10;310.6 -27.8 8;304.8 97.1 12];pos=[263;151];
z=observation(pos,[10;-10],G(1,:),cfg);tr.position=pos;tr.frame.heading=deg2rad(-9);tr.frame.headingStd=0;
f=paper_target_policy('init',3);f.ready=true;f.heading=deg2rad(-35);f.headingStd=0;f.change=deg2rad(-38);f.changeStd=0;f.fitBlock=1;
o=paper_target_policy('step',f,z,R,G(1,:),G,1,0,1,tr,[.01;.01;.98],true,true,1,cfg);
assert(~o{1}.turnFrameValid && ~o{3}.turnAccepted && o{2}~=2);
fprintf('PASS frame acquired mid-turn cannot extrapolate another full corner\n');

% Recovery must not immediately undo a physically confirmed turn by picking
% the nearer incoming-road source. It remains free to recover along the
% outgoing corridor, including when the vehicle approaches the serving cell.
for triggerReason=[1 2],for withAlternative=[false true]
 G=[133 81 20;71.4 7 8;133 -30 8];if withAlternative,G=[G;140 10 8];end
 pos=[133;2];z=observation(pos,[0;12],G(1,:),cfg);tr=paper_route_tracker('init',cfg);
 o=paper_route_tracker('step',tr,z,R,G(1,:),.02,2,1,cfg);tr=o{1};
 tr.frame.ready=true;tr.frame.heading=-pi/2;tr.position=pos;
 f=paper_target_policy('init',size(G,1));f.ptc.lastModel=2;f.pendingManeuver=2;f.pendingHeading=pi/2;f.pendingHeadingStd=0;
 f=paper_target_policy('commit',f,0,triggerReason,cfg);
 o=paper_target_policy('step',f,z,R,G(1,:),G,1,.02,2,tr,[.75;.125;.125],true,true,1,cfg);
 if withAlternative,assert(o{2}==4 && o{3}.reason==2);else,assert(o{2}==0);end
end,end
fprintf('PASS turn commitment prevents rollback without blocking outgoing recovery\n');

% DTC may accumulate earlier than the stricter PTC motion-confidence gate.
% If its already-selected target and observed turn sign agree with the raw
% turn model, retain the outgoing context without inventing a PTC event.
G=[180 100 8;305 97 12;208 196 10];pos=[250;155];z=observation(pos,[13;3],G(1,:),cfg);
tr=paper_route_tracker('init',cfg);o=paper_route_tracker('step',tr,z,R,G(1,:),0,1,1,cfg);tr=o{1};
tr.frame.ready=true;tr.frame.heading=deg2rad(44);tr.frame.headingStd=deg2rad(.5);tr.position=pos;
f=paper_target_policy('init',3);f.lastServing=1;f.turnFrameChecked=true;f.turnFrameValid=true;
f.fitBlock=1;f.ready=true;f.heading=deg2rad(26);f.headingStd=deg2rad(20);f.change=deg2rad(-16);f.changeStd=deg2rad(1);f.dtc(2)=15;
o=paper_target_policy('step',f,z,R,G(1,:),G,1,0,1,tr,[.29;.06;.65],true,true,16,cfg);
assert(o{2}==2 && o{3}.reason==2 && ~o{3}.turnAccepted && o{1}.pendingManeuver==3);
f=paper_target_policy('commit',o{1},0,2,cfg);assert(f.commitActive);
fprintf('PASS early distance recovery retains coherent outgoing turn context\n');

% Pair one policy state with rotated observations, cells and tracker poses.
% Reflection also swaps the physical left/right posterior indices.
s=struct('speed',12,'radius',12,'distance',40,'lateral',12,'height',-6.5, ...
 'preTime',2,'postTime',.75,'label',3,'rotation',0,'translation',[0;0],'noiseScale',1);
d=global_maneuver_case(cfg,s,92001);G=[d.g;-150 19 8;-70 -80 8;-70 100 8];
a=policyTrace(d,G,cfg);angle=.83;Q=[cos(angle) -sin(angle);sin(angle) cos(angle)];
rot=d;rot.Z(1,:,:)=wrap(d.Z(1,:,:)+angle);rot.initialObservation(1)=wrap(d.initialObservation(1)+angle);
rot.g(1:2)=(Q*d.g(1:2).').';GG=G;GG(:,1:2)=(Q*G(:,1:2).').';b=policyTrace(rot,GG,cfg);
assert(isequal(a.candidates,b.candidates) && isequal(a.reasons,b.reasons));
poison=d;poison.position(:)=1e12;poison.velocity(:)=-1e12;poison.scenario.label=2;
b=policyTrace(poison,G,cfg);assert(isequaln(a,b));
fprintf('PASS rotated policy actions and hidden truth isolation\n');

segments=[0 1 1 5 true .1 1 1;1 1.1 0 NaN false NaN NaN 0;1.1 2.1 2 5 true .1 1 1;2.1 3 2 15 true 0 0 1];
m=poor_link_metrics(segments);assert(abs(m.longestPoorOrInterruptedSeconds-2.1)<1e-12 && abs(m.poorConnectedSeconds-2)<1e-12);
fprintf('PASS poor-link accounting cannot hide outage through handover interruptions\n');
fprintf('ALL_TARGET_POLICY_TESTS_PASSED\n');

function z=observation(p,v,g,cfg)
rel=[p-g(1:2)';cfg.hUE-g(3)];d=norm(rel);z=[atan2(rel(2),rel(1));atan2(rel(3),norm(rel(1:2)));d;-v.'*rel(1:2)/d];
end
function result=policyTrace(d,G,cfg)
f=paper_target_policy('init',size(G,1));tr=paper_route_tracker('init',cfg);nb=size(d.Z,3);
result.candidates=zeros(4,nb);result.reasons=zeros(4,nb);
for l=1:nb,for i=1:4
 t=d.t(i,l);z=d.Z(:,i,l);o=paper_route_tracker('step',tr,z,d.R,d.g,t,l,i,cfg);tr=o{1};
 o=paper_target_policy('step',f,z,d.R,d.g,G,1,t,l,tr,o{3},o{4},true,16,cfg);f=o{1};
 result.candidates(i,l)=o{2};result.reasons(i,l)=o{3}.reason;
end,end
end
function a=wrap(a),a=atan2(sin(a),cos(a));end
