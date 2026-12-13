function run_innovation_smoke()
e=innovation_setup();cfg=e.cfg;test_information_interfaces();
cfg.Tsim=12;sc=build_scenario(cfg);geo=prepare_resource_scene(precompute_route(sc,cfg,1,700001),sc);
a=simulate_resource_baseline(geo,sc,cfg,e.legacyPHY,'DIST',cfg.innovation.K,0,true);
b=simulate_information_handover(geo,sc,cfg,e.legacyPHY,e.profile,e.bank,'OFF',700001);
ma=account_throughput_profile(a.rec.segments,cfg,e.profile,e.bank);
assert(isequal(a.events,b.events) && a.pingpong==b.pingpong,'lbs:DistFidelity','DIST event mismatch');
assert(abs(ma.throughputMbps-b.metrics.throughputMbps)<1e-8 && abs(ma.BER-b.metrics.BER)<1e-10,'lbs:DistPHYFidelity','DIST payload mismatch');
fprintf('PASS DIST exact events=%d throughput=%.9f BER=%.9g\n',a.nHO,ma.throughputMbps,ma.BER);
t=tic;v=simulate_information_handover(geo,sc,cfg,e.legacyPHY,e.profile,e.bank,'VALUE',700001);
fprintf('INNOVATION_SMOKE VALUE elapsed=%.2fs calls=%d plannerSeconds=%.3f probes=%d HO=%d BER=%.7g thr=%.9f outage=%.6f\n', ...
 toc(t),v.plannerCalls,v.plannerSeconds,v.broker.neighbourRequests,v.nHO,v.metrics.BER,v.metrics.throughputMbps,v.metrics.serviceOutageFraction);
out=fullfile(e.root,'experiments','calibration','smoke.mat');save(out,'a','b','v','cfg');
end
