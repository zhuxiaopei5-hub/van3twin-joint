function groups=test_replan_motion(e)
cfg=e.cfg;cfg.innovation.robustMotion=true;groups=0;g=[-20 0 8];R=diag([1e-8 1e-8 1e-6 .01]);m=innovation_motion('init');
for k=0:100
 t=k*.005;p=[3+10*t;2];rel=[p;cfg.hUE]-g.';z=[atan2(rel(2),rel(1));asin(rel(3)/norm(rel));norm(rel);0];
 m=innovation_motion('observe',m,z,g,t,cfg,R);
end
assert(m.ready && norm(m.velocity-[10;0])<1e-6 && abs(m.turnRate)<1e-8);groups=groups+1;
old=m;g2=[20 0 8];rel=[p;cfg.hUE]-g2.';z=[atan2(rel(2),rel(1));asin(rel(3)/norm(rel));norm(rel)+20;0];
m=innovation_motion('observe',m,z,g2,t+.005,cfg,R);
assert(~m.ready && isempty(m.t) && norm(m.velocity-old.velocity)<1e-12);groups=groups+1;
st=struct('position',[0;0],'velocity',[10;0],'turnRate',.5,'positionStd',1,'velocityStd',2,'turnRateStd',.1);
[x,spread]=innovation_motion_path(st,[0 .5 1]);assert(norm(x(:,3)-[20*sin(.5);20*(1-cos(.5))])<1e-12);
assert(all(diff(spread)>0));groups=groups+1;
G=[-20 0 8;20 0 8];m=old;m.ready=true;m.velocity=[10;0];m.velocityStd=.1;
a=innovation_dispatch_quality(1,1,2,[20;0],[.99;.99],m,G,cfg,e.profile,e.bank);
assert(strcmp(a.status,'reject') && strcmp(a.reason,'confirmed-poor-target'));groups=groups+1;
a=innovation_dispatch_quality(1,1,2,[20;20],[.99;.7],m,G,cfg,e.profile,e.bank);assert(strcmp(a.status,'request'));groups=groups+1;
m.velocity=[-10;0];a=innovation_dispatch_quality(1,1,2,[20;20],[.99;.99],m,G,cfg,e.profile,e.bank);
assert(strcmp(a.status,'reject') && strcmp(a.reason,'behind-confident-motion'));groups=groups+1;
m.ready=false;a=innovation_dispatch_quality(1,1,2,[20;20],[.99;.99],m,G,cfg,e.profile,e.bank);
assert(strcmp(a.status,'reject') && strcmp(a.reason,'motion-reacquisition'));groups=groups+1;
a=innovation_dispatch_quality(1,1,2,[0;20],[.99;.99],m,G,cfg,e.profile,e.bank);assert(strcmp(a.status,'allow'));groups=groups+1;
st=struct('time',1,'serving',1,'position',[5;0],'velocity',[10;0],'dtc',[0;16],'K',16,'G',G, ...
 'psi',[0;pi],'distanceCandidate',2,'spentProbeBits',0,'pendingProbe',true,'lastProbe',[-inf;-inf], ...
 'controlHold',.02,'retentionHealthy',true);
p=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),cfg);assert(abs(p.events(1,1)-.02)<1e-10);groups=groups+1;
b=predict_link_belief('init',2,cfg);
for site=1:2
 msg=struct('cell',site,'valid',true,'deliveryTime',1,'acquiredTime',.99,'snr',20-40*(site==2), ...
  'position',[5;0],'variance',1,'id',site,'type','neighbour');b=predict_link_belief('update',b,msg,1,G,st.psi,cfg);
end
% A changed PHY model cannot inherit an old Gaussian response curve.
x=reshape([8 11 13 20],2,1,2);a=innovation_link_success(x,2.3,e.profile,e.bank);bank=e.bank;
bank(e.profile.cdmGroups,3).bler=bank(e.profile.cdmGroups,3).bler*.5;
single=innovation_link_success(reshape([8 11 13 20],1,1,4),2.3,e.profile,e.bank);assert(max(abs(single(:)-a(:)))<1e-12);
changed=innovation_link_success(x,2.3,e.profile,bank);restored=innovation_link_success(x,2.3,e.profile,e.bank);
assert(isequal(a,restored) && any(changed(:,:,:,1)>a(:,:,:,1)+1e-5,'all'));groups=groups+1;
plan=replan_information_report(st,b,cfg,e.profile,e.bank);
assert(~strcmp(plan.kind,'switch') && isempty(plan.reportCache));groups=groups+1;
end
