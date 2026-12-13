function groups=test_observable_policy_value(e)
cfg=e.cfg;groups=0;
% Delivered-feedback guard and anticipated guard share exactly one rule.
st=struct('time',2,'serving',1,'retentionHealthy',false);
b=predict_link_belief('init',2,cfg);b.time(:)=1.99;b.delivery(:)=2;b.variance(:)=1;
f=innovation_recovery_response_cache(2,cfg,e.profile,e.bank,b.variance(1),b.variance(2), ...
 sqrt(b.fastVariance(1)),sqrt(b.fastVariance(2)),2);
for current=[-15 5 10 20]
 for neighbour=[0 10 20 30]
  a=innovation_recovery_response(f,current,neighbour);
  d=innovation_report_recovery(st,b,current,neighbour,2,cfg,e.profile,e.bank);
  assert(isequal(a.allowed,d.allowed) && abs(a.gainLowerBits-d.gainLowerBits)<1e-8);
 end
end
groups=groups+1;
% A query cannot choose separately in two indistinguishable latent worlds.
% In particular the negative outcome is retained, not clipped to zero.
q=zeros(48,1);net=[10*ones(24,1);-50*ones(24,1)];
cache=struct('currentLatent',q-15,'currentNoise',2,'neighbourLatent',q+30,'neighbourNoise',2, ...
 'values',[q net],'outages',zeros(48,2),'penalty',[0 0],'allowed',[true false], ...
 'base',q,'baseOut',q,'incumbentOut',q,'recovery',f);
chosen=innovation_report_choice(cache,[-15;-15],[30;30],cfg);
assert(isequal(chosen,[2;2]) && mean(cache.values(:,chosen(1)))==-20);
groups=groups+1;
% Modelled dispatch latency loses exactly the additional whole NR packets.
early=cfg;early.innovation.modelDispatchTiming=false;
f0=innovation_recovery_response_cache(2,early,e.profile,e.bank,1,1,0,0,2);
f1=innovation_recovery_response_cache(2,cfg,e.profile,e.bank,1,1,0,0,2);
g=innovation_packet_grid(cfg,e.profile,e.bank,2,2+cfg.innovation.qualityWindow);
t0=2+cfg.innovation.reportDecisionDelay+cfg.T_prepISAC+cfg.innovation.handoverInterruptionPrior;
t1=t0+cfg.innovation.dispatchDecisionDelay;
lost=sum(g.tbs(g.start>=t0-1e-12 & g.start<t1-1e-12 & g.finish<=2.1+1e-12));
assert(abs(sum(f0.targetWeights-f1.targetWeights)-lost)<1e-6);groups=groups+1;
% The anticipated serving report really has arrived at the probe delivery.
for delivery=0:.00073:.15
 acquired=innovation_serving_report_clock(delivery,cfg);
 if isfinite(acquired)
  [~,ready]=innovation_next_ul(acquired+cfg.innovation.servingDelay,cfg);
  [~,nextReady]=innovation_next_ul(acquired+cfg.innovation.servingPeriod+cfg.innovation.servingDelay,cfg);
  assert(ready<=delivery+1e-10 && nextReady>delivery-1e-10);
 end
end
groups=groups+1;
% A short feedback recovery has the same return opportunity as execution.
G=[-20 0 8;20 0 8];
st=struct('time',2,'serving',1,'position',[-5;0],'velocity',[-10;0],'dtc',[0;0], ...
 'K',16,'G',G,'psi',[0;pi]);
cfg.innovation.returnHoldDown=0;
short=struct('kind','recovery_switch','target',2,'delay',cfg.innovation.computeDelay,'protectionEnd',.1);
a=rollout_dist_reference(st,short,cfg);short.protectionEnd=cfg.innovation.horizon;
d=rollout_dist_reference(st,short,cfg);
assert(size(a.events,1)>1 && a.terminalServing==1 && size(d.events,1)==1 && d.terminalServing==2);
groups=groups+1;
% The modelled eligibility agrees with the independent execution gate on
% healthy/poor, fresh/stale, forward/backward and reacquisition fixtures.
st=struct('time',2,'serving',1,'position',[0;0],'velocity',[10;0], ...
 'G',G,'velocityStd',.1,'motionReady',true);
actions=struct('kind','switch','target',2,'delay',cfg.innovation.reportDecisionDelay);
b=predict_link_belief('init',2,cfg);b.time(:)=1.99;
for ready=[false true]
 for direction=[-1 1]
  st.motionReady=ready;st.velocity=direction*[10;0];m=struct('ready',ready,'velocity',st.velocity,'velocityStd',.1);
  f=innovation_dispatch_value_cache(st,b,actions,cfg,e.profile,e.bank,2,1.99,2,1.99);
  for source=[-15 8 11 20]
   for target=[-10 8 11 20]
    predicted=innovation_dispatch_value_mask(f,source,target);
    actual=innovation_dispatch_quality(2+actions.delay,1,2,[source;target],b.time,m,G,cfg,e.profile,e.bank);
    assert(predicted==strcmp(actual.status,'allow'));
   end
  end
 end
end
groups=groups+1;
% Report-generated deferral expires at its delivered replanning horizon.
st=struct('time',2,'serving',1,'position',[5;0],'velocity',[10;0], ...
 'dtc',[0;16],'K',16,'G',G,'psi',[0;pi]);
action=struct('kind','probe_defer','target',2,'delay',.2,'activationDelay',0,'endDelay',.4);
a=rollout_dist_reference(st,action,cfg);
assert(~isempty(a.events) && abs(a.events(1,1)-.4)<1e-10);groups=groups+1;
end
