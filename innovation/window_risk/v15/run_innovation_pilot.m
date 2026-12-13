function run_innovation_pilot(runId,dataset,routes,phase)
% One dataset worker. Checkpoints bind source, config and the fixed seed list.
if nargin<3,routes=1:6;end
if nargin<4,phase='pilot';end
assert(ismember(dataset,{'synthetic','osm'}));e=innovation_setup();cfg=e.cfg;revision=innovation_revision(e.root);
V=load(fullfile(e.root,'experiments','calibration','validation.mat'));
assert(V.passed && isequal(V.revision,revision),'lbs:InnovationValidation','Current implementation has not passed validation');
innovation_warmup(e);
nSeeds=cfg.innovation.pilotSeedsPerRoute;seedBase=710000;
if strcmp(phase,'full')
 gate=jsondecode(fileread(fullfile(e.root,'experiments','pilot',runId,'gate.json')));
 assert(gate.passed,'lbs:PilotGate','Pilot acceptance has not passed');
 assert(isequal({gate.sourceRevision.files.path},{revision.files.path}) && isequal({gate.sourceRevision.files.sha256},{revision.files.sha256}));
 nSeeds=20;seedBase=910000;cfg.innovation.methods=cfg.innovation.primaryMethods;
end
out=fullfile(e.root,'experiments',phase,runId,[dataset '_r' sprintf('%d',routes)]);if ~exist(out,'dir'),mkdir(out);end
fid=fopen(fullfile(out,'revision.json'),'w');fprintf(fid,'%s\n',jsonencode(revision,PrettyPrint=true));fclose(fid);
fid=fopen(fullfile(out,'methods.json'),'w');fprintf(fid,'%s\n',jsonencode(cfg.innovation.methods));fclose(fid);
c=cfg;datasetIndex=1;
if strcmp(dataset,'osm')
 datasetIndex=2;c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);
 rt=precompute_osm_raytrace(sc,c,fullfile(e.reference,'results_osm','osm_raytrace_cache.mat'));
else,sc=build_scenario(c);rt=[];end
rows=struct([]);completed=false(6,nSeeds);traces=cell(6,numel(c.innovation.pilotRegimes),numel(c.innovation.methods));file=fullfile(out,'checkpoint.mat');
if exist(file,'file')
 old=load(file);assert(isequal(old.revision,revision) && isequal(old.c,c),'lbs:StalePilot','Source/config changed; use a new runId');
 rows=old.rows;completed=old.completed;traces=old.traces;
end
timer=tic;
for route=routes
 for j=1:nSeeds
  if completed(route,j),continue;end
  seed=seedBase+(datasetIndex-1)*6*nSeeds+(route-1)*nSeeds+j;
  if strcmp(dataset,'osm'),original=precompute_route_osm(sc,rt,c,route,seed);else,original=precompute_route(sc,c,route,seed);end
  for reg=1:numel(c.innovation.pilotRegimes)
   regime=c.innovation.pilotRegimes{reg};geo=innovation_stress_scene(original,c,regime);geo=prepare_resource_scene(geo,sc);
   worldFile=fullfile(out,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed));
   if exist(worldFile,'file'),world=load(worldFile,'geo');assert(isequaln(world.geo,geo));else,save(worldFile,'geo','-v7');end
   sceneHash=innovation_file_sha256(worldFile);
   executionOrder=circshift(1:numel(c.innovation.methods),[0 mod(seed+reg,numel(c.innovation.methods))]);
   for k=executionOrder
    method=c.innovation.methods{k};tt=tic;
    if ismember(method,{'DIST','full'})
     r=evaluate_resource_method(geo,sc,c,e.legacyPHY,method,c.innovation.K,true);
     [m,windows]=innovation_metrics(r.rec.segments,zeros(0,2),c,e.profile,e.bank);
     ho=r.nHO;pp=r.pingpong;probes=0;cpu=0;maximum=0;reserved=0;extraUL=0;planCalls=0;misses=0;reportCalls=0;reportSeconds=0;reportMaximum=0;reportMisses=0;dispatchCalls=0;dispatchSeconds=0;dispatchMaximum=0;dispatchMisses=0;triggerCalls=0;triggerSeconds=0;triggerMaximum=0;triggerMisses=0;
     if j==1,traces{route,reg,k}=struct('result',r,'metrics',m,'windows',windows);end
    else
     r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,method,seed);
     m=r.metrics;ho=r.nHO;pp=r.pingpong;probes=r.broker.neighbourRequests;cpu=r.plannerSeconds;
     maximum=r.plannerMaximumSeconds;reserved=r.reservedProbeBits;extraUL=probes*c.innovation.reportPRBs*c.innovation.reportSymbols;planCalls=r.plannerCalls;misses=r.deadlineMisses;
     reportCalls=numel(r.probeDecisions);reportSeconds=0;reportMaximum=0;reportMisses=0;
     if reportCalls>0,reportSeconds=sum([r.probeDecisions.guardSeconds]);reportMaximum=max([r.probeDecisions.guardSeconds]);reportMisses=sum([r.probeDecisions.deadlineMiss]);end
     dispatchCalls=r.dispatchCalls;dispatchSeconds=r.dispatchSeconds;dispatchMaximum=r.dispatchMaximumSeconds;dispatchMisses=r.dispatchMisses;triggerCalls=r.triggerCalls;triggerSeconds=r.triggerSeconds;triggerMaximum=r.triggerMaximumSeconds;triggerMisses=r.triggerDeadlineMisses;
     if j==1,traces{route,reg,k}=r;end
     save(fullfile(out,sprintf('trace_%s_route%d_seed%d_%s.mat',regime,route,seed,method)),'r','-v7');
    end
    row=struct('dataset',string(dataset),'regime',string(regime),'route',route,'seed',seed,'sceneHash',string(sceneHash),'method',string(method), ...
     'BER',m.BER,'throughputMbps',m.throughputMbps,'serviceOutageFraction',m.serviceOutageFraction, ...
     'serviceOutageSeconds',m.serviceOutageSeconds,'windowP05Mbps',m.windowP05Mbps, ...
     'handovers',ho,'pingpong',pp,'probeCount',probes,'probeResourceFraction',m.probeResourceFraction, ...
     'probeLostBits',m.probeLostBits,'handoverLostBits',m.handoverLostBits,'crcLostBits',m.crcLostBits, ...
     'scheduledBits',m.scheduledBits,'deliveredBits',m.deliveredBits,'reservedProbeBits',reserved, ...
     'servingULPRBSymbols',m.reservedServingULPRBSymbols,'neighbourULPRBSymbols',extraUL, ...
     'plannerCalls',planCalls,'plannerSeconds',cpu,'plannerMaximumSeconds',maximum,'deadlineMisses',misses,'executionSeconds',toc(tt), ...
     'reportCalls',reportCalls,'reportSeconds',reportSeconds,'reportMaximumSeconds',reportMaximum,'reportDeadlineMisses',reportMisses, ...
     'dispatchCalls',dispatchCalls,'dispatchSeconds',dispatchSeconds,'dispatchMaximumSeconds',dispatchMaximum,'dispatchDeadlineMisses',dispatchMisses, ...
     'triggerCalls',triggerCalls,'triggerSeconds',triggerSeconds,'triggerMaximumSeconds',triggerMaximum,'triggerDeadlineMisses',triggerMisses, ...
     'longestPoorOrInterruptedSeconds',m.longestPoorOrInterruptedSeconds,'wallSeconds',geo.T);
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
    fprintf('PILOT %s %s route=%d seed=%d %s thr=%.6f BER=%.6g outage=%.5f HO=%d PP=%d probes=%d seconds=%.2f\n', ...
     dataset,regime,route,seed,method,m.throughputMbps,m.BER,m.serviceOutageFraction,ho,pp,probes,row.executionSeconds);
   end
  end
  completed(route,j)=true;save(file,'rows','completed','traces','revision','c','routes','-v7');
  writetable(struct2table(rows),fullfile(out,'per_scene_metrics.csv'));
  fprintf('PILOT_CHECKPOINT %s completed=%d elapsed=%.1f\n',dataset,sum(completed,'all'),toc(timer));
 end
end
assert(all(completed(routes,:),'all'));
fprintf('PILOT_WORKER_COMPLETE %s rows=%d elapsed=%.1f\n',dataset,numel(rows),toc(timer));
end
