function run_replan_regressions(runId)
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup();innovation_warmup(e);
ref=jsondecode(fileread(fullfile(root,'reference_previous.json')));ref.project=fullfile(root,ref.project);
cases={'synthetic','sensor_bias',2,710003;'synthetic','sensor_bias',6,710012; ...
 'osm','margin6',4,710019;'osm','margin6',5,710021;'synthetic','margin6',6,710012; ...
 'synthetic','nominal',1,710001;'osm','nominal',6,710024};
out=fullfile(root,'experiments','regressions',runId);if ~exist(out,'dir'),mkdir(out);end
revision=innovation_revision(root);rows=struct([]);
for i=1:size(cases,1)
 dataset=cases{i,1};regime=cases{i,2};route=cases{i,3};seed=cases{i,4};c=e.cfg;c.innovation.enforceRuntimeDeadline=false;
 folder=fullfile(ref.project,'experiments','pilot',ref.previousRun,[dataset '_r123456']);
 world=load(fullfile(folder,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed)),'geo');geo=world.geo;
 if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);else,sc=build_scenario(c);end
 old=load(fullfile(folder,sprintf('trace_%s_route%d_seed%d_VALUE.mat',regime,route,seed)),'r');
 r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',seed);
 save(fullfile(out,sprintf('%s_%s_route%d_seed%d.mat',dataset,regime,route,seed)),'r','c','revision','-v7');
 q=struct('dataset',string(dataset),'regime',string(regime),'route',route,'seed',seed, ...
  'previousThroughputMbps',old.r.metrics.throughputMbps,'throughputMbps',r.metrics.throughputMbps, ...
  'previousBER',old.r.metrics.BER,'BER',r.metrics.BER,'previousPingpong',old.r.pingpong,'pingpong',r.pingpong, ...
  'previousOutageFraction',old.r.metrics.serviceOutageFraction,'outageFraction',r.metrics.serviceOutageFraction, ...
  'probeCount',r.broker.neighbourRequests,'probeFraction',r.metrics.probeResourceFraction,'reportReplans',numel(r.reportPlans), ...
  'dispatchChecks',r.dispatchCalls,'dispatchMaximumSeconds',r.dispatchMaximumSeconds);
 if isempty(rows),rows=q;else,rows(end+1)=q;end %#ok<AGROW>
 writetable(struct2table(rows),fullfile(out,'metrics.csv'));
 fprintf('REGRESSION %s %s r%d thr%.4f>%.4f PP%d>%d BER%.5g>%.5g probes%d replans%d\n', ...
  dataset,regime,route,q.previousThroughputMbps,q.throughputMbps,q.previousPingpong,q.pingpong,q.previousBER,q.BER,q.probeCount,q.reportReplans);
end
end
