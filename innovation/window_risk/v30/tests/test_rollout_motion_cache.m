function groups=test_rollout_motion_cache(e)
cfg=e.cfg;G=[-20 -10 8;20 10 8;0 35 8];
for omega=[-.5 0 .5]
 for phase=[0 .0017 .0193]
  st=struct('time',2+phase,'serving',1,'position',[-5;0],'velocity',[10;2], ...
   'turnRate',omega,'dtc',[0;8;2],'K',16,'G',G,'psi',[0;pi;-pi/2], ...
   'positionStd',.5,'velocityStd',.3,'turnRateStd',.1,'vetoUntil',[-inf;2.2;-inf], ...
   'returnProtectionUntil',[-inf;-inf;2.35]);
  for kind={'baseline','incumbent','switch','recovery_switch','probe_defer','resume'}
   a=struct('kind',kind{1},'target',2,'delay',.13,'activationDelay',.03,'endDelay',.4,'protectionEnd',.4);
   x=rollout_dist_reference(st,a,cfg);y=legacy_rollout_scalar(st,a,cfg);
   assert(isequal(x.events,y.events) && isequal(x.segments,y.segments) && x.terminalServing==y.terminalServing);
  end
 end
end
groups=1;
end
