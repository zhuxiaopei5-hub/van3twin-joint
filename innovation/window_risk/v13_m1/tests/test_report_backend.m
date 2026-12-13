function groups=test_report_backend(e)
cfg=e.cfg;cfg.innovation.evidenceFallback=false;stream=RandStream('mt19937ar','Seed',730778);groups=0;
% Verify sorting/array optimization preserves the previous continuous policy.
for trial=1:40
 N=48;A=2+mod(trial,6);K=[1 7 192];K=K(1+mod(trial,3));
 x=randn(stream,N,1);v=100e6+randn(stream,N,A)*1e6;o=randi(stream,3,N,A)*.1;
 cache=struct('currentLatent',8+x,'currentNoise',2,'neighbourLatent',13+randn(stream,N,1),'neighbourNoise',2, ...
  'values',v,'outages',o,'penalty',rand(stream,1,A)*1e4,'allowed',rand(stream,1,A)>.1, ...
  'base',v(:,1),'baseOut',o(:,1),'incumbentOut',o(:,1));
 s=8+randn(stream,1,K)*8;n=13+randn(stream,1,K)*8;
 [old,a]=legacy_report_choice(cache,s,n,cfg);prepared=innovation_prepare_cache(cache);
 [now,b]=innovation_report_choice(prepared,s,n,cfg);
 assert(isequal(old,now) && isequal(a.fallback,b.fallback));
 assert(max(abs(a.effectiveWorlds-b.effectiveWorlds))<1e-10);
end
groups=groups+1;
cfg.innovation.evidenceFallback=true;cache=innovation_report_fixture(cfg,e.profile,e.bank);
[selected,d]=innovation_report_choice(cache,[30 8 0],[ -20 13 -20],cfg);
assert(selected(1)==cache.fallback.holdIndex && d.evidenceHold(1));
assert(~d.evidenceHold(2) && selected(3)==1 && ~d.evidenceHold(3));
without=cfg;without.innovation.evidenceFallback=false;
selected=innovation_report_choice(cache,30,-20,without);assert(selected==1);groups=groups+1;
% A bounded hold must expire at the same model time used in execution.
st=struct('time',2,'serving',1,'position',[5;0],'velocity',[10;0], ...
 'dtc',[0;16],'K',16,'G',[-20 0 8;20 0 8]);
a=struct('kind','brief_defer','target',2,'delay',.2,'activationDelay',0,'endDelay',.24);
path=rollout_dist_reference(st,a,cfg);assert(~isempty(path.events) && abs(path.events(1,1)-.24)<1e-10);groups=groups+1;
end
