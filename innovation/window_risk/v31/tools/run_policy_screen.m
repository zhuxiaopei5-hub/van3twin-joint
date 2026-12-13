function run_policy_screen(runId,routes,methods)
% Saved-world paired development screen. It never opens the 910xxx suite.
if nargin<1,runId='v31_screen01';end
if nargin<2,routes=[1 6];end
if nargin<3,methods={'VALUE','NO_CONTINUATION_ENVELOPE','LEGACY_VALUE'};end
e=innovation_setup();revision=innovation_revision(e.root);
V=load(fullfile(e.root,'experiments/calibration/validation.mat'));
assert(V.passed && isequal(V.revision,revision),'lbs:CandidateValidation','Validate this source/model before screening');
original=fullfile(fileparts(e.root),'v13','experiments','pilot','v13');
out=fullfile(e.root,'experiments/screen',runId);if ~exist(out,'dir'),mkdir(out);end
protocol=struct('runId',runId,'routes',routes,'methods',{methods},'seedFamily',710000,'seedsPerRoute',1, ...
 'regimes',{{'nominal','margin6','sensor_bias'}},'sourceRevision',revision,'referenceRun','v13', ...
 'role','development screen; no promotion and no change to original performance gate', ...
 'runnerSha256',innovation_file_sha256([mfilename('fullpath') '.m']));
protocolFile=fullfile(out,'protocol.json');
if exist(protocolFile,'file'),old=jsondecode(fileread(protocolFile));assert(strcmp(jsonencode(old),jsonencode(jsondecode(jsonencode(protocol)))),'lbs:StaleScreen','Screen protocol changed');
else,fid=fopen(protocolFile,'w');fprintf(fid,'%s\n',jsonencode(protocol,PrettyPrint=true));fclose(fid);end
checkpoint=fullfile(out,'checkpoint.mat');rows=struct([]);
if exist(checkpoint,'file'),old=load(checkpoint);assert(isequal(old.revision,revision));rows=old.rows;end
innovation_warmup(e);start=tic;
for d=1:2
 c=e.cfg;dataset='synthetic';if d==2,dataset='osm';c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);else,sc=build_scenario(c);end
 sourceFolder=fullfile(original,[dataset '_r123456']);
 for route=routes
  seed=710000+(d-1)*12+(route-1)*2+1;
  for reg=1:3
   regime=c.innovation.pilotRegimes{reg};worldFile=fullfile(sourceFolder,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed));
   world=load(worldFile,'geo');geo=world.geo;sceneHash=innovation_file_sha256(worldFile);
   order=circshift(1:numel(methods),[0 mod(seed+reg,numel(methods))]);
   for k=order
    method=methods{k};
    if ~isempty(rows) && any(strcmp({rows.dataset},dataset) & strcmp({rows.regime},regime) & [rows.route]==route & strcmp({rows.method},method)),continue;end
    local=c;executionMethod=method;
    tt=tic;r=simulate_information_handover(geo,sc,local,e.legacyPHY,e.profile,e.bank,executionMethod,seed);m=r.metrics;mm=local;
    assert(m.probeResourceFraction<=c.innovation.probeBudgetFraction+1e-10);
    assert(abs(m.scheduledBits-m.deliveredBits-m.crcLostBits-m.handoverLostBits-m.probeLostBits)<.001);
    reports=r.probeDecisions;reportSwitch=0;reportDefer=0;reportMisses=0;replanCount=0;reportCpu=0;
    if ~isempty(reports),reportSwitch=sum(strcmp({reports.branch},'switch'));reportDefer=sum(contains({reports.branch},'defer'));reportMisses=sum([reports.deadlineMiss]);replanCount=sum([reports.replanned]);reportCpu=sum([reports.guardSeconds]);end
    row=struct('dataset',dataset,'regime',regime,'route',route,'seed',seed,'sceneHash',sceneHash,'method',method,...
     'throughputMbps',m.throughputMbps,'BER',m.BER,'serviceOutageFraction',m.serviceOutageFraction,'windowP05Mbps',m.windowP05Mbps,...
     'handovers',r.nHO,'pingpong',r.pingpong,'probeCount',r.broker.neighbourRequests,'probeResourceFraction',m.probeResourceFraction,...
     'probeLostBits',m.probeLostBits,'handoverLostBits',m.handoverLostBits,'crcLostBits',m.crcLostBits,'scheduledBits',m.scheduledBits,'deliveredBits',m.deliveredBits,...
     'plannerCalls',r.plannerCalls,'plannerSeconds',r.plannerSeconds,'plannerMaximumSeconds',r.plannerMaximumSeconds,'deadlineMisses',r.deadlineMisses,...
     'dispatchCalls',r.dispatchCalls,'dispatchDeadlineMisses',r.dispatchMisses,'reportCalls',numel(reports),'reportSwitches',reportSwitch,'reportDeferrals',reportDefer,'reportReplans',replanCount,...
     'reportDeadlineMisses',reportMisses,'reportSeconds',reportCpu,'wallSeconds',geo.T,'executionSeconds',toc(tt));
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
    save(fullfile(out,sprintf('trace_%s_%s_r%d_%s.mat',dataset,regime,route,method)),'r','mm','-v7');
    save(checkpoint,'rows','revision','protocol','-v7');writetable(struct2table(rows),fullfile(out,'per_scene_metrics.csv'));
    fprintf('SCREEN %s %s route%d %s thr %.6f outage %.5f probes %d switches %d CPU %.2fs\n',dataset,regime,route,method,m.throughputMbps,m.serviceOutageFraction,row.probeCount,reportSwitch,row.executionSeconds);
   end
  end
 end
end
assert(numel(rows)==2*numel(routes)*3*numel(methods));
fprintf('CANDIDATE_SCREEN_COMPLETE rows=%d elapsed %.1f\n',numel(rows),toc(start));
end
