function run_controlled_ablations(runId,dataset)
% Isolate algorithm modules with the same fixed external computation delay.
% Primary measured-deadline trials and their gate remain untouched.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup();innovation_warmup(e);
source=fullfile(root,'experiments','pilot',runId,[dataset '_r123456']);a=load(fullfile(source,'checkpoint.mat'),'c','revision');
revision=innovation_revision(root);assert(isequal(a.revision,revision));c=a.c;c.innovation.enforceRuntimeDeadline=false;
if strcmp(dataset,'osm'),sc=build_osm_scenario(c);else,sc=build_scenario(c);end
out=fullfile(root,'experiments','controlled',runId,[dataset '_r123456']);if ~exist(out,'dir'),mkdir(out);end
methods={'VALUE','NO_EVIDENCE','NO_QUERY_VALUE'};T=readtable(fullfile(source,'per_scene_metrics.csv'),TextType='string');T=T(T.method=="DIST",:);
rows=struct([]);completed=false(height(T),1);checkpoint=fullfile(out,'checkpoint.mat');
if exist(checkpoint,'file')
 old=load(checkpoint);assert(isequal(old.revision,revision) && isequal(old.c,c));rows=old.rows;completed=old.completed;
end
meta=struct('sourceRevision',revision,'methods',{methods},'fixedComputeSeconds',c.innovation.computeDelay, ...
 'fixedReportDecisionSeconds',c.innovation.reportDecisionDelay,'enforceMeasuredDeadline',false, ...
 'runnerSha256',innovation_file_sha256([mfilename('fullpath') '.m']), ...
 'scope','Algorithm-module isolation only; primary measured-deadline performance gate is unchanged');
fid=fopen(fullfile(out,'protocol.json'),'w');fprintf(fid,'%s\n',jsonencode(meta,PrettyPrint=true));fclose(fid);
for i=1:height(T)
 if completed(i),continue;end
 regime=char(T.regime(i));route=T.route(i);seed=T.seed(i);
 worldFile=fullfile(source,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed));
 assert(strcmp(innovation_file_sha256(worldFile),T.sceneHash(i)));world=load(worldFile,'geo');geo=world.geo;
 for k=1:numel(methods)
  method=methods{k};r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,method,seed);m=r.metrics;
  row=struct('dataset',string(dataset),'regime',string(regime),'route',route,'seed',seed,'sceneHash',T.sceneHash(i),'method',string(method), ...
   'BER',m.BER,'throughputMbps',m.throughputMbps,'serviceOutageFraction',m.serviceOutageFraction, ...
   'handovers',r.nHO,'pingpong',r.pingpong,'probeCount',r.broker.neighbourRequests,'probeResourceFraction',m.probeResourceFraction, ...
   'scheduledBits',m.scheduledBits,'deliveredBits',m.deliveredBits,'crcLostBits',m.crcLostBits, ...
   'handoverLostBits',m.handoverLostBits,'probeLostBits',m.probeLostBits,'rootCalls',r.plannerCalls,'measuredRootMaximumSeconds',r.plannerMaximumSeconds);
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
  save(fullfile(out,sprintf('trace_%s_route%d_seed%d_%s.mat',regime,route,seed,method)),'r','-v7');
  fprintf('CONTROLLED %s %s route=%d seed=%d %s thr=%.6f PP=%d probes=%d\n',dataset,regime,route,seed,method,m.throughputMbps,r.pingpong,r.broker.neighbourRequests);
 end
 completed(i)=true;save(checkpoint,'rows','completed','revision','c','-v7');writetable(struct2table(rows),fullfile(out,'per_scene_metrics.csv'));
end
assert(all(completed));fprintf('CONTROLLED_ABLATIONS_COMPLETE %s rows%d\n',dataset,numel(rows));
end
