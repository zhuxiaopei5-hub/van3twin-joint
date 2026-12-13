function result=test_information_interfaces()
e=innovation_setup();cfg=e.cfg;p=e.profile;bank=e.bank;groups=0;
assert(abs(innovation_lower_tail([-10;0;10],[.05;.9;.05],.1)+5)<1e-12);groups=groups+1;
b=observation_broker('init',2,cfg);
[b,ok,r,reason]=observation_broker('request_neighbour',b,1,2,0,[0;0],cfg,p,bank);
assert(~ok && strcmp(reason,'budget') && isempty(r));groups=groups+1;
[b,ok,r,~]=observation_broker('request_neighbour',b,1,2,4,[0;0],cfg,p,bank);assert(ok);
assert(mod(r.start+.0000001,.01)+cfg.innovation.probeDuration<=.005+.000001);
[b,m]=observation_broker('poll',b,r.acquiredTime-1e-6,cfg);assert(isempty(m));
b=observation_broker('acquire',b,r.id,r.acquiredTime,7,0,false,[0;0],cfg);
[b,m]=observation_broker('poll',b,r.deliveryTime-1e-6,cfg);assert(isempty(m));
[b,m]=observation_broker('poll',b,r.deliveryTime,cfg);assert(numel(m)==1 && m.snr==7 && m.valid);
assert(~isfield(m,'privateValue'));groups=groups+1;
[b,m]=observation_broker('poll',b,r.deliveryTime+.001,cfg);assert(isempty(m));groups=groups+1;
b=observation_broker('init',2,cfg);[b,r]=observation_broker('request_serving',b,1,1,cfg);
b=observation_broker('acquire',b,r.id,1,20,0,true,[0;0],cfg);
[b,m]=observation_broker('poll',b,r.deliveryTime,cfg);assert(~m.valid && b.dropped==1);groups=groups+1;
b=observation_broker('init',2,cfg);slow=cfg;slow.innovation.servingDelay=.2;
[b,r]=observation_broker('request_serving',b,1,1,slow);b=observation_broker('acquire',b,r.id,1,20,0,false,[0;0],slow);
[~,m]=observation_broker('poll',b,r.deliveryTime,slow);assert(m.expired && ~m.valid);groups=groups+1;
for t=0:.00037:.09
 [a,z,~]=innovation_probe_slot(t,cfg,p,bank);epochs=floor(a/cfg.dT)-1:ceil(z/cfg.dT)+1;
 radar=reshape(cfg.measOffsets(:)+epochs*cfg.dT,[],1);assert(~any(radar>=a-1e-10 & radar<z-1e-10));
 assert(mod(a+1e-10,.01)+z-a<=.005+1e-9);
end
groups=groups+1;
S=[0 .1 1 20 1 0 0 1];[m,~]=innovation_metrics(S,[.00401 .00402],cfg,p,bank);
assert(m.probeLostBits>0 && abs(m.scheduledBits-m.deliveredBits-m.crcLostBits-m.handoverLostBits-m.probeLostBits)<1e-5);
[base,~]=innovation_metrics(S,zeros(0,2),cfg,p,bank);assert(base.probeLostBits==0);groups=groups+1;
S2=[0 .003 1 20 1 0 0 1;.003 .007 0 NaN 0 NaN NaN 0;.007 .1 2 20 1 0 0 1];
[m,~]=innovation_metrics(S2,[.004 .005],cfg,p,bank);assert(m.probeLostBits==0 && m.handoverLostBits>0);groups=groups+1;
% A protocol/report time a few rounding ulps after a slot boundary must use
% the same whole-packet eligibility as the frozen accounting function.
S3=[0 .004+3e-13 0 NaN 0 NaN NaN 0;.004+3e-13 .1 1 20 1 0 0 1];
[m,w]=innovation_metrics(S3,zeros(0,2),cfg,p,bank);
assert(abs(sum(w.deliveredBits)-m.deliveredBits)<1e-3);groups=groups+1;
b=predict_link_belief('init',2,cfg);message=struct('cell',2,'valid',true,'deliveryTime',2,'acquiredTime',1.99, ...
 'snr',12,'position',[0;0],'variance',1,'id',1);G=[-20 0 8;20 0 8];psi=[0;pi];
failed=false;try,predict_link_belief('update',b,message,1.5,G,psi,cfg);catch err,failed=strcmp(err.identifier,'lbs:FutureMessage');end
assert(failed);groups=groups+1;
b=predict_link_belief('update',b,message,2,G,psi,cfg);old=b;
message.acquiredTime=1;message.deliveryTime=2.1;message.snr=-50;
b=predict_link_belief('update',b,message,2.1,G,psi,cfg);assert(isequaln(b,old));groups=groups+1;
prediction=predict_link_belief('predict',b,zeros(2,2),[2 3],G,psi,cfg);
assert(abs(prediction.mean(2,2)-prediction.mean(2,1))<1e-12 && prediction.std(2,2)>prediction.std(2,1));groups=groups+1;
st=struct('time',2,'serving',1,'position',[-.1;0],'velocity',[10;0],'dtc',[0;0], ...
 'K',cfg.innovation.K,'G',G,'psi',psi,'distanceCandidate',0,'spentProbeBits',0,'pendingProbe',false,'lastProbe',[-inf;-inf]);
path=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),cfg);assert(~isempty(path.events));groups=groups+1;
committed=st;committed.position=[-5;0];committed.velocity=[-10;0];
path=rollout_dist_reference(committed,struct('kind','switch','target',2,'delay',cfg.innovation.computeDelay),cfg);
assert(size(path.events,1)==1 && path.events(1,5)==2 && path.terminalServing==2);groups=groups+1;
committed.dtc(2)=16;committed.vetoUntil=[-inf;committed.time+cfg.innovation.horizon];
path=rollout_dist_reference(committed,struct('kind','incumbent','target',0,'delay',0),cfg);
assert(isempty(path.events) && path.terminalServing==1);groups=groups+1;
unconfirmed=st;unconfirmed.distanceCandidate=2;unconfirmed.dtc(2)=16;
unconfirmed.spentProbeBits=cfg.innovation.probeBudgetFraction*innovation_capacity(cfg,p,bank,unconfirmed.time);
unknown=predict_link_belief('init',2,cfg);
plan=plan_information_handover(unconfirmed,unknown,cfg,p,bank);
assert(~strcmp(plan.kind,'switch') && ~strcmp(plan.kind,'probe'));groups=groups+1;
forbidden=st;forbidden.geo=struct();failed=false;
try,plan_information_handover(forbidden,b,cfg,p,bank);catch err,failed=strcmp(err.identifier,'lbs:PrivatePlannerInput');end
assert(failed);groups=groups+1;
% A single fade must not become a persistent outage; two consistent shifts
% must still be detected promptly from delivered reports.
b=predict_link_belief('init',2,cfg);
for j=1:40
 message.cell=1;message.id=j;message.acquiredTime=j*.02;message.deliveryTime=j*.02+.005;message.snr=15;
 b=predict_link_belief('update',b,message,message.deliveryTime,G,psi,cfg);
end
message.id=41;message.acquiredTime=.82;message.deliveryTime=.825;message.snr=-15;
b=predict_link_belief('update',b,message,.825,G,psi,cfg);
q=predict_link_belief('predict',b,zeros(2,1),.825,G,psi,cfg);assert(q.mean(1)>10);
message.id=42;message.acquiredTime=.84;message.deliveryTime=.845;
b=predict_link_belief('update',b,message,.845,G,psi,cfg);
q=predict_link_belief('predict',b,zeros(2,1),.845,G,psi,cfg);assert(q.mean(1)<-10);groups=groups+1;
x=reshape([8 10 12 14],2,1,2);a=innovation_link_success(x,0,p,bank);
phy=bank(p.cdmGroups,3);expected=1-interp1(phy.snr_dB,phy.bler,x,'linear');
assert(max(abs(a(:,:,:,1)-expected),[],'all')<1e-12);groups=groups+1;
delayed=st;path=rollout_dist_reference(delayed,struct('kind','resume','target',0,'delay',.4,'activationDelay',.3),cfg);
% The DIST handover before a future probe remains possible; reserving a
% future pilot does not create free early suppression of the baseline.
assert(~isempty(path.events) && path.events(1,1)<.3);groups=groups+1;
% A report far outside the predictive support cannot inherit a coarse-bin
% switch. Joint conditioning must also reject a recovered serving link.
q=linspace(-1,1,48)';cache=struct('currentLatent',8+q,'currentNoise',2,'neighbourLatent',15+q,'neighbourNoise',2, ...
 'values',[100+q 110+q]*1e6,'outages',zeros(48,2),'penalty',[0 0],'allowed',[true true], ...
 'base',(100+q)*1e6,'baseOut',zeros(48,1),'incumbentOut',zeros(48,1));
[selected,diagnostic]=innovation_report_choice(cache,8,-20,cfg);assert(selected==1 && diagnostic.fallback);groups=groups+1;
selected=innovation_report_choice(cache,[8 30],[15 15],cfg);assert(selected(1)==2 && selected(2)==1);groups=groups+1;
health=innovation_health_monitor('init');
for j=1:5
 message.type='serving';message.cell=1;message.id=j;message.acquiredTime=j*.02;message.deliveryTime=j*.02+.005;message.valid=true;message.snr=20;
 health=innovation_health_monitor('observe',health,message,1,cfg,p,bank);
end
assert(health.known && ~health.poor);groups=groups+1;
for j=6:10
 message.id=j;message.acquiredTime=j*.02;message.snr=0;
 health=innovation_health_monitor('observe',health,message,1,cfg,p,bank);
end
assert(health.known && health.poor);message.cell=2;message.id=11;message.acquiredTime=.22;
health=innovation_health_monitor('observe',health,message,2,cfg,p,bank);assert(~health.known);groups=groups+1;
phy=bank(p.cdmGroups,3);mu=11;sigma=2;z=(-10:.0005:10)';x=mu+sigma*z;
numeric=trapz(z,(1-interp1(phy.snr_dB,phy.bler,min(max(x,phy.snr_dB(1)),phy.snr_dB(end)),'linear')).*exp(-z.^2/2)/sqrt(2*pi));
analytic=innovation_gaussian_success(mu,sigma,phy);assert(abs(analytic-numeric)<1e-7);groups=groups+1;
groups=groups+test_report_backend(e);
groups=groups+test_replan_motion(e);
groups=groups+test_global_windows(e);
groups=groups+test_report_recovery(e);
groups=groups+test_window_risk(e);
groups=groups+test_dispatch_maintenance(e);
groups=groups+test_observable_policy_value(e);
groups=groups+test_fast_control_context(e);
groups=groups+test_return_protocol(e);
groups=groups+test_protection_horizon(e);
groups=groups+test_rollout_motion_cache(e);
groups=groups+test_calendar_capacity(e);
groups=groups+test_candidate_pool_preservation(e);
groups=groups+test_continuation_envelope(e);
result=struct('passed',true,'groups',groups);fprintf('INFORMATION_INTERFACE_TESTS_PASSED groups=%d\n',groups);
end
