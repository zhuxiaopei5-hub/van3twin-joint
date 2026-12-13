%TEST_SIX_GLOBAL Physical geometry, observation and equivariance checks.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
cfg=lbs_config();g=[20 -30 8];u=[-100;40;-8;3];o=six_geom_ekf('embed',u,g,cfg);x=o{1};
for m=1:3
 o=six_geom_ekf('model',x,m,g,cfg);J=zeros(6);
 for k=1:6
  h=1e-5;xa=x;xb=x;xa(k)=xa(k)+h;xb(k)=xb(k)-h;
  a=six_geom_ekf('model',xa,m,g,cfg);b=six_geom_ekf('model',xb,m,g,cfg);J(:,k)=(a{1}-b{1})/(2*h);
 end
 assert(norm(J-o{2},'fro')<1e-5);
end
o=six_geom_ekf('measurement',x,g,cfg);J=zeros(4,6);
for k=1:6
 h=1e-5;xa=x;xb=x;xa(k)=xa(k)+h;xb(k)=xb(k)-h;
 a=six_geom_ekf('measurement',xa,g,cfg);b=six_geom_ekf('measurement',xb,g,cfg);J(:,k)=(a{1}-b{1})/(2*h);
end
assert(norm(J-o{2},'fro')<1e-5);fprintf('PASS geometric six-state model and raw radar Jacobians\n');
s=struct('speed',12,'radius',12,'preTime',2.5,'postTime',.75,'distance',60,'lateral',35, ...
 'height',-6.5,'label',2,'rotation',0,'translation',[0;0],'noiseScale',1);
a=global_maneuver_case(cfg,s,20001);ra=six_track_case(a,cfg);
s.rotation=1.13;s.translation=[500;-700];b=global_maneuver_case(cfg,s,20001);rb=six_track_case(b,cfg);
assert(max(abs(ra.p(:)-rb.p(:)))<1e-7);
assert(max(abs(ra.pKinematic(:)-rb.pKinematic(:)))<1e-7);
Q=[cos(s.rotation),-sin(s.rotation);sin(s.rotation),cos(s.rotation)];
expected=Q*reshape(ra.x(3:4,:,:),2,[])+s.translation;
assert(max(abs(expected-reshape(rb.x(3:4,:,:),2,[])),[],'all')<1e-6);
fprintf('PASS rotation and translation equivariance without true-heading input\n');
% Reflect the complete physical experiment: true left becomes true right.
b=a;b.Z(1,:,:)=-a.Z(1,:,:);b.initialObservation(1)=-a.initialObservation(1);
b.g(2)=-a.g(2);rb=six_track_case(b,cfg);
assert(max(abs(ra.p([1 3 2],:,:)-rb.p),[],'all')<1e-7);
fprintf('PASS reflection swaps physical left/right exactly once\n');
% Both same-label opposite-side paths must retain physical turn direction.
s.rotation=0;s.translation=[0;0];s.lateral=-35;b=global_maneuver_case(cfg,s,20001);rb=six_track_case(b,cfg);
[~,ma]=max(ra.blockP(:,end));[~,mb]=max(rb.blockP(:,end));assert(ma==2 && mb==2);
fprintf('PASS physical left label on both sides of the serving gNB\n');
% Truth and future observations are isolated from the inference prefix.
b=a;b.position(:)=1e9;b.velocity(:)=-1e9;b.scenario.label=3;b.Z(:,:,end)=b.Z(:,:,end)+[.01;0;2;.2];
rb=six_track_case(b,cfg);assert(isequal(ra.p(:,:,1:end-1),rb.p(:,:,1:end-1)));
fprintf('PASS six-state truth and future isolation\n');
% Full and permuted blocks share a prediction; probabilities and state means
% close identically regardless of observation order.
f=six_geom_ekf('init',a.initialObservation,a.R,a.g,cfg);
for order={[1 2 3 4],[4 2 1 3]}
 b=six_geom_ekf('begin',f,a.g,cfg);pred=b.pred;
 for i=order{1},o=six_geom_ekf('observe',b,a.Z(:,i,1),a.R);b=o{1};assert(isequal(b.pred,pred));end
 o=six_geom_ekf('finish',b);
 if order{1}(1)==1,ref=o;else,assert(norm(o{2}-ref{2})<1e-10 && norm(o{3}-ref{3})<1e-10);end
 assert(min(eig((o{4}+o{4}.')/2))>-1e-8);
end
fprintf('PASS common-prior block averaging and semidefinite angular geometry\n');
fprintf('ALL_SIX_GLOBAL_UNIT_TESTS_PASSED\n');

% Event-engine smoke across every real synthetic route; no quadrant errors.
addpath(fullfile(root,'L1_interruption'),fullfile(root,'L3_link'));
c=cfg;c.Tsim=2;sc=build_scenario(c);S=load(fullfile(root,'results','L3_phy_lut.mat'));phy=S.phy;
for route=1:6
 geo=precompute_route(sc,c,route,21000+route);
 r=simulate_route(geo,sc,c,phy,'PROB6_GEOM',16,0,true);
 assert(isfinite(r.thr) && abs(r.connectedTime+r.Tint-r.T)<1e-8);
 assert(all(isfinite(r.rec.estimatedPosition(:,isfinite(r.rec.p(1,:)))),'all'));
end
% Unobserved tangential true velocity cannot change the policy.
[~,serving]=max(geo.rsrp_cb(:,1));rel=geo.pos(:,1,1)-sc.gNB(serving,1:2)';
tangent=[-rel(2);rel(1)]/norm(rel);changed=geo;changed.vel(:,1,1)=changed.vel(:,1,1)+20*tangent;
a=simulate_route(geo,sc,c,phy,'PROB6_GEOM',16,0,true);
b=simulate_route(changed,sc,c,phy,'PROB6_GEOM',16,0,true);
assert(max(abs(a.rec.p(:)-b.rec.p(:)),[],'omitnan')<1e-8 && isequaln(a.events,b.events));
fprintf('PASS six-route event integration and hidden tangential velocity isolation\n');
fprintf('ALL_SIX_GLOBAL_INTEGRATION_TESTS_PASSED\n');

% Changing serving sensor reprojects only angular geometry; world position,
% physical velocity and their covariance survive a zero-time round trip.
f=six_geom_ekf('init',a.rec.observations(:,1),eye(4),sc.gNB(1,:),cfg);
g1=sc.gNB(1,:);g2=[350 60 22];zero=cfg;zero.dT=0;
b=six_geom_ekf('begin',f,g2,zero);f2=f;f2.x=b.pred;f2.P=b.cov;
c=six_geom_ekf('begin',f2,g1,zero);
assert(max(abs(c.pred(3:6,:)-f.x(3:6,:)),[],'all')<1e-10);
assert(max(abs(c.cov(3:6,3:6,:)-f.P(3:6,3:6,:)),[],'all')<1e-10);
fprintf('PASS serving-sensor reanchor preserves global kinematics and covariance\n');

% A committed turn holds its context until stable, then permits a fresh
% straight context without repeated decisions for the same completed turn.
frame=six_intent('init',0);covariance=eye(6)*.01;committed=false;recovered=false;
for t=0:.02:5
 phase=min(max((t-2)/1.5,0),1);yaw=pi+phase*pi/2;
 state=[0;0;0;0;12*cos(yaw);12*sin(yaw)];
 io=six_intent('step',frame,state,covariance,t,cfg);frame=io{1};
 if t>=2.5 && ~committed,frame=six_intent('commit',frame);assert(frame.consumed);committed=true;end
 if committed && t>4 && io{3} && io{2}(1)>.9,recovered=true;end
end
assert(recovered);fprintf('PASS committed-turn context recovers for subsequent intersections\n');
fprintf('ALL_SIX_GLOBAL_HANDOVER_TESTS_PASSED\n');
