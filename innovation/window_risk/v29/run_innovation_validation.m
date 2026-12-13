function run_innovation_validation()
e=innovation_setup();cfg=e.cfg;unit=test_information_interfaces();innovation_warmup(e);timer=tic;rows=struct([]);
for d=1:2
 c=cfg;dataset='synthetic';if d==2,dataset='osm';c.speed=14;c.blockLen=165;
  sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(e.reference,'results_osm','osm_raytrace_cache.mat'));
 else,sc=build_scenario(c);end
 for route=[1 6]
  seed=700100+d*10+route;
  if d==1,geo=precompute_route(sc,c,route,seed);else,geo=precompute_route_osm(sc,rt,c,route,seed);end
  geo=prepare_resource_scene(geo,sc);
  a=simulate_resource_baseline(geo,sc,c,e.legacyPHY,'DIST',c.innovation.K,0,true);
  b=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,'OFF',seed);
  m=account_throughput_profile(a.rec.segments,c,e.profile,e.bank);
  assert(isequal(a.events,b.events) && a.pingpong==b.pingpong);
  assert(abs(m.throughputMbps-b.metrics.throughputMbps)<1e-8 && abs(m.BER-b.metrics.BER)<1e-10);
  row=struct('dataset',dataset,'route',route,'seed',seed,'exactEvents',true, ...
   'throughputDifference',m.throughputMbps-b.metrics.throughputMbps,'BERDifference',m.BER-b.metrics.BER);
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
  fprintf('PASS INNOVATION_DIST_FIDELITY %s route=%d HO=%d throughput=%.9f\n',dataset,route,a.nHO,m.throughputMbps);
 end
end
c=cfg;c.Tsim=8;c.innovation.enforceRuntimeDeadline=false;
% Hold the external compute-time input fixed while poisoning only future
% channel/measurement inputs. Production trials retain measured deadlines.
sc=build_scenario(c);geo=prepare_resource_scene(precompute_route(sc,c,1,700555),sc);
cut=7;future=geo;blocks=(0:geo.nb-1)*cfg.dT>=cut;
future.h_snr(:,:,blocks)=future.h_snr(:,:,blocks)*single(.01);
future.measNoise(:,:,blocks)=future.measNoise(:,:,blocks)+100;
a=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',700555);
b=simulate_information_handover(future,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',700555);
assert(isequal(a.events(a.events(:,1)<cut,:),b.events(b.events(:,1)<cut,:)));
pa=a.plans;pb=b.plans;if ~isempty(pa),pa=pa([pa.time]<cut);end;if ~isempty(pb),pb=pb([pb.time]<cut);end
assert(numel(pa)==numel(pb) && ~isempty(pa));
for j=1:numel(pa)
 assert(isequal(pa(j).kind,pb(j).kind) && pa(j).target==pb(j).target && pa(j).time==pb(j).time);
 assert(pa(j).maxMessageDelivery<=pa(j).time+1e-10 && pa(j).maxMessageAcquisition<=pa(j).time+1e-10);
end
ra=a.reportPlans;rb=b.reportPlans;if ~isempty(ra),ra=ra([ra.time]<cut);end;if ~isempty(rb),rb=rb([rb.time]<cut);end
assert(numel(ra)==numel(rb));
for j=1:numel(ra)
 assert(isequal(ra(j).kind,rb(j).kind) && ra(j).target==rb(j).target && ra(j).time==rb(j).time);
 assert(ra(j).maxMessageDelivery<=ra(j).time+1e-10);
end
fprintf('PASS report-replanning future isolation (%d prior report plans)\n',numel(ra));
fprintf('PASS future channel/measurement poisoning leaves all prior actions unchanged (%d prior plans)\n',numel(pa));
fastScene=geo;beforeStress=(0:geo.nb-1)*c.dT>=6;
fastScene.h_snr(:,:,beforeStress)=fastScene.h_snr(:,:,beforeStress)*single(.1);
future=fastScene;blocks=(0:geo.nb-1)*c.dT>=cut;
future.h_snr(:,:,blocks)=future.h_snr(:,:,blocks)*single(.01);
fa=simulate_information_handover(fastScene,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',700555);
fb=simulate_information_handover(future,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',700555);
fpa=fa.plans([fa.plans.time]<cut);fpb=fb.plans([fb.plans.time]<cut);
assert(numel(fpa)==numel(fpb) && any([fpa.fastRecovery]));
for j=1:numel(fpa)
 assert(strcmp(fpa(j).kind,fpb(j).kind) && fpa(j).target==fpb(j).target && fpa(j).time==fpb(j).time);
 if fpa(j).fastRecovery
  assert(fpa(j).decisionBudgetSeconds==c.innovation.reportDecisionDelay && ...
   abs(fpa(j).applyTime-fpa(j).time-c.innovation.reportDecisionDelay)<1e-10);
 end
end
assert(isequal(fa.events(fa.events(:,1)<cut,:),fb.events(fb.events(:,1)<cut,:)));
fprintf('PASS fast recovery future isolation and charged latency (%d fast plans)\n',sum([fpa.fastRecovery]));
passed=true;revision=innovation_revision(e.root);out=fullfile(e.root,'experiments','calibration','validation.mat');
save(out,'passed','unit','rows','revision','cfg');
fid=fopen(fullfile(e.root,'experiments','calibration','validation.json'),'w');
fprintf(fid,'%s\n',jsonencode(struct('passed',true,'interfaceGroups',unit.groups,'exactBaselineCases',numel(rows), ...
 'futurePoisoningPassed',true,'fastRecoveryFuturePoisoningPassed',true,'fastPlansChecked',sum([fpa.fastRecovery]), ...
 'priorReportPlansChecked',numel(ra),'priorPlansChecked',numel(pa),'elapsedSeconds',toc(timer)),PrettyPrint=true));fclose(fid);
fprintf('INNOVATION_VALIDATION_COMPLETE units=%d exactBaselineCases=%d elapsed=%.1fs\n',unit.groups,numel(rows),toc(timer));
end
