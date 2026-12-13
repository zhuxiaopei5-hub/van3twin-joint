function run_maintenance_equivalence(mode,outFolder)
% Matched deterministic-latency regression, explicitly not the performance gate.
e=innovation_setup();original=fullfile(fileparts(e.root),'v13');
assert(startsWith(which('simulate_information_handover'),fullfile(e.root,'src')));
assert(startsWith(which('innovation_dispatch_quality'),fullfile(e.root,'src')));
if ~exist(outFolder,'dir'),mkdir(outFolder);end
innovation_warmup(e);rows=struct([]);
for d=1:2
 c=e.cfg;c.innovation.enforceRuntimeDeadline=false;dataset='synthetic';
 if d==2,dataset='osm';c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);else,sc=build_scenario(c);end
 for route=[1 6]
  seed=710000+(d-1)*12+(route-1)*2+1;
  for reg=1:3
   regime=c.innovation.pilotRegimes{reg};file=fullfile(original,'experiments/pilot/v13',[dataset '_r123456'],sprintf('world_%s_route%d_seed%d.mat',regime,route,seed));
   w=load(file,'geo');r=simulate_information_handover(w.geo,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',seed);
   dest=fullfile(outFolder,sprintf('original_%s_%s_r%d.mat',dataset,regime,route));
   if strcmp(mode,'original')
    save(dest,'r','c','-v7');continue;
   end
   a=load(dest,'r','c');old=a.r;
   eventEqual=isequal(old.events,r.events);
   throughputDelta=r.metrics.throughputMbps-old.metrics.throughputMbps;berDelta=r.metrics.BER-old.metrics.BER;
   windowDelta=max(abs(r.windows.deliveredBits-old.windows.deliveredBits));
   assert(eventEqual && abs(throughputDelta)<1e-8 && abs(berDelta)<1e-12 && windowDelta<.001);
   assert(r.metrics.serviceOutageFraction==old.metrics.serviceOutageFraction && r.broker.neighbourRequests==old.broker.neighbourRequests && r.pingpong==old.pingpong);
   row=struct('dataset',dataset,'regime',regime,'route',route,'seed',seed,'eventsExactlyEqual',eventEqual, ...
    'throughputDifferenceMbps',throughputDelta,'BERDifference',berDelta,'maximumWindowDifferenceBits',windowDelta);
   if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
   fprintf('MAINTENANCE_EQUIVALENCE %s %s r%d delta %.3g Mbps events exact %d\n',dataset,regime,route,throughputDelta,eventEqual);
  end
 end
end
if strcmp(mode,'original'),fprintf('ORIGINAL_V13_REGRESSION_SAVED cases 12\n');return;end
writetable(struct2table(rows),fullfile(outFolder,'equivalence.csv'));
report=struct('passed',true,'cases',numel(rows),'eventsExactlyEqual',all([rows.eventsExactlyEqual]), ...
 'maximumAbsoluteThroughputDifferenceMbps',max(abs([rows.throughputDifferenceMbps])), ...
 'maximumAbsoluteBERDifference',max(abs([rows.BERDifference])), ...
 'maximumWindowDifferenceBits',max([rows.maximumWindowDifferenceBits]), ...
 'enforceMeasuredDeadline',false,'protocolDelaysCharged',true,'scope','Fixed-latency algorithm regression, not a production performance pass. Actual CPU deadlines remain enabled in the maintenance configuration.');
fid=fopen(fullfile(outFolder,'equivalence.json'),'w');fprintf(fid,'%s\n',jsonencode(report,PrettyPrint=true));fclose(fid);
fprintf('V13_MAINTENANCE_EQUIVALENCE_PASSED cases %d\n',numel(rows));
end
