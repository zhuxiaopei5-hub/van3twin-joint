function run_certificate_age_controlled(controlled)
if nargin<1,controlled=true;end
e=innovation_setup();revision=innovation_revision(e.root);V=load(fullfile(e.root,'experiments/calibration/validation.mat'));assert(V.passed && isequal(V.revision,revision));
base=fullfile(fileparts(e.root),'v29','experiments','pilot','v29_dev01');
runId='v32_age_check';regimes=1:3;if controlled,runId='v32_age_controlled';regimes=3;end
out=fullfile(e.root,'experiments/screen',runId);if ~exist(out,'dir'),mkdir(out);end
protocol=struct('sourceRevision',revision,'scope','Targeted paired regression on the two physical base cases containing an over-age model-certificate event in v29; Selected sensor_bias cases with fixed protocol delays and post-cut measured-deadline rejection disabled for module isolation; diagnostic only, not the original measured-deadline gate.','methods',{{'VALUE','NO_CERTIFICATE_AGE_FIX'}},'seedFamily',710000,'reserved910Used',false,'enforceMeasuredDeadline',~controlled,'diagnosticOnly',controlled,'runnerSha256',innovation_file_sha256([mfilename('fullpath') '.m']));
fid=fopen(fullfile(out,'protocol.json'),'w');fprintf(fid,'%s\n',jsonencode(protocol,PrettyPrint=true));fclose(fid);
innovation_warmup(e);rows=struct([]);
for d=1:2
 dataset='synthetic';route=6;seed=710012;
 if d==2,dataset='osm';route=1;seed=710014;end
 folder=fullfile(base,[dataset '_r123456']);Z=load(fullfile(folder,'checkpoint.mat'),'c');c=Z.c;c.innovation=e.cfg.innovation;c.innovation.enforceRuntimeDeadline=~controlled;
 if d==1,sc=build_scenario(c);else,sc=build_osm_scenario(c);end
 for reg=regimes
  regime=c.innovation.pilotRegimes{reg};world=fullfile(folder,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed));W=load(world,'geo');geo=W.geo;hash=innovation_file_sha256(world);
  order=circshift(1:2,[0 mod(seed+reg,2)]);
  for k=order
   mode=protocol.methods{k};tt=tic;r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,mode,seed);m=r.metrics;
   assert(m.probeResourceFraction<=.001+1e-10 && abs(m.scheduledBits-m.deliveredBits-m.crcLostBits-m.handoverLostBits-m.probeLostBits)<.001);
   oldAgeEvents=0;logs=r.dispatchLog;
   if ~isempty(logs),oldAgeEvents=sum(strcmp({logs.reason},'predicted-usable-target') & [logs.certificateAge]>.5+1e-10);end
   if strcmp(mode,'VALUE'),assert(oldAgeEvents==0);end
   row=struct('dataset',dataset,'regime',regime,'route',route,'seed',seed,'sceneHash',hash,'method',mode,'throughputMbps',m.throughputMbps,'BER',m.BER,'serviceOutageFraction',m.serviceOutageFraction,'probeCount',r.broker.neighbourRequests,'probeResourceFraction',m.probeResourceFraction,'handovers',r.nHO,'pingpong',r.pingpong,'overAgeCertificateLogs',oldAgeEvents,'deadlineMisses',r.deadlineMisses,'executionSeconds',toc(tt));
   if isempty(rows),rows=row;else,rows(end+1)=row;end
   save(fullfile(out,sprintf('trace_%s_%s_%s.mat',dataset,regime,mode)),'r','c','-v7');save(fullfile(out,'checkpoint.mat'),'rows','revision','protocol','-v7');writetable(struct2table(rows),fullfile(out,'per_scene_metrics.csv'));
   fprintf('AGE_CHECK %s %s %s thr%.6f outage%.5f probes%d oldAgeLogs%d\n',dataset,regime,mode,m.throughputMbps,m.serviceOutageFraction,row.probeCount,oldAgeEvents);
  end
 end
end
assert(numel(rows)==4*numel(regimes));fprintf('CERTIFICATE_AGE_CHECK_COMPLETE rows%d controlled%d\n',numel(rows),controlled);
end
