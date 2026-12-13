function replay_v9_failures()
root=fileparts(fileparts(mfilename('fullpath')));ref=jsondecode(fileread(fullfile(root,'reference_previous.json')));ref.project=fullfile(root,ref.project);
cases={'synthetic','sensor_bias',2,710003;'synthetic','sensor_bias',6,710012; ...
 'osm','margin6',4,710019;'osm','margin6',5,710021;'synthetic','margin6',6,710012};
for i=1:size(cases,1)
 d=cases{i,1};reg=cases{i,2};route=cases{i,3};seed=cases{i,4};folder=fullfile(ref.project,'experiments/pilot/v9',[d '_r123456']);
 a=load(fullfile(folder,sprintf('trace_%s_route%d_seed%d_VALUE.mat',reg,route,seed)),'r');r=a.r;
 fprintf('\nCASE %s %s r%d s%d throughput%.5f PP%d\n',d,reg,route,seed,r.metrics.throughputMbps,r.pingpong);
 for j=1:numel(r.eventLog)
  x=r.eventLog(j);s=x.source;g=x.target;
  fprintf('EVENT %.5f %d>%d %s current%.1f(age%.3f) target%.1f(age%.3f) v[%.2f,%.2f] pos[%.2f,%.2f] veto%.3f\n', ...
   x.time,s,g,x.origin,x.lastSNR(s),x.time-x.lastAcquisition(s),x.lastSNR(g),x.time-x.lastAcquisition(g),x.velocity(1),x.velocity(2),x.position(1),x.position(2),x.vetoUntil(g));
 end
 for j=1:numel(r.probeDecisions)
  x=r.probeDecisions(j);fprintf('REPORT %.5f src%d measured%d cur%.1f nei%.1f %s to%d ESS%.1f support%.1f miss%d\n',x.time,x.source,x.measuredCell,x.servingSNR,x.neighbourSNR,x.branch,x.target,x.effectiveWorlds,x.supportSquared,x.deadlineMiss);
 end
end
end
