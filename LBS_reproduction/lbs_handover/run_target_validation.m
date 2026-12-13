%RUN_TARGET_VALIDATION New policy validation before any full-route execution.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
 fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_target_config();revision=target_revision(root);
old=load(fullfile(root,'results_original_reference','validation_nseeds20','validation.mat'));
assert(old.passed && isequal(old.revision,paper_revision(root)),'Original six-state core changed');
gates=struct('minimumCorrectRecovery',.99,'maximumWrongTargetRate',.01, ...
 'maximumNewBERIncrease',1e-4,'minimumThroughputDifference',-.5,'maximumUnexplainedPoorSpell',5, ...
 'maximumMaterialRegressionFraction',.25,'maximumExtraHandovers',.25,'maximumPingpongCaseRate',.1);
out=fullfile(root,'results_target_repair','validation');if ~exist(out,'dir'),mkdir(out);end
checkpoint=fullfile(out,'progress.mat');primitiveRows=struct([]);integrationRows=struct([]);donePrimitive=false(2,2,3,4);doneIntegration=false(4,10);
if exist(checkpoint,'file')
 C=load(checkpoint);assert(isequal(C.revision,revision) && isequal(C.cfg,cfg));
 primitiveRows=C.primitiveRows;integrationRows=C.integrationRows;donePrimitive=C.donePrimitive;doneIntegration=C.doneIntegration;
end
geometry=[7 20 7 -18.5;13 45 9 -6.5;19 80 12 -18.5];angles=[0 .7 1.9 -2.1];noiseLevels=[1 5];sides=[1 -1];timer=tic;
for ni=1:2,for si=1:2,for g=1:3,for a=1:4
 if donePrimitive(ni,si,g,a),continue;end
 s=struct('speed',geometry(g,1),'distance',geometry(g,2),'lateral',sides(si)*geometry(g,3), ...
  'height',geometry(g,4),'radius',12,'preTime',5,'postTime',.1,'label',1, ...
  'rotation',angles(a),'translation',[123;-57],'noiseScale',noiseLevels(ni));
 Q=[cos(s.rotation) -sin(s.rotation);sin(s.rotation) cos(s.rotation)];
 local=[0 0;-s.distance-70 s.lateral+7;-s.distance-35 s.lateral-85;-s.distance-35 s.lateral+85];
 for j=1:10
  seed=81000+100*g+j;d=global_maneuver_case(cfg,s,seed);G=[(Q*local.'+s.translation).',8*ones(4,1)];G(1,:)=d.g;
  tr=paper_route_tracker('init',cfg);f=paper_target_policy('init',4);candidate=0;decisionTime=NaN;
  wrongClass=2+mod(j,2);p=.01*ones(3,1);p(wrongClass)=.98;
  for l=1:size(d.Z,3)
   if d.t(1,l)>=5,break;end
   for i=1:4
    t=d.t(i,l);z=d.Z(:,i,l);o=paper_route_tracker('step',tr,z,d.R,d.g,t,l,i,cfg);tr=o{1};
    o=paper_target_policy('step',f,z,d.R,d.g,G,1,t,l,tr,p,o{4},true,16,cfg);f=o{1};
    if o{2}>0,candidate=o{2};decisionTime=t;break;end
   end
   if candidate>0,break;end
  end
  row=struct('geometry',g,'rotation',s.rotation,'side',sides(si),'noiseScale',noiseLevels(ni),'seed',seed, ...
   'forcedWrongModel',wrongClass,'candidate',candidate,'correct',candidate==2,'wrongTarget',candidate>0 && candidate~=2,'decisionSeconds',decisionTime);
  if isempty(primitiveRows),primitiveRows=row;else,primitiveRows(end+1)=row;end %#ok<SAGROW>
 end
 donePrimitive(ni,si,g,a)=true;save(checkpoint,'primitiveRows','integrationRows','donePrimitive','doneIntegration','revision','cfg');
 if a==4,fprintf('TARGET_VALIDATION primitive noise=%d side=%d geometry=%d, %d cases, %.1fs\n',noiseLevels(ni),sides(si),g,numel(primitiveRows),toc(timer));end
end,end,end,end
P=load(fullfile(root,'results','L3_phy_lut.mat'));datasets={'synthetic','synthetic','osm','osm'};routes=[1 5 2 6];
for ds=1:4
 c=cfg;if strcmp(datasets{ds},'synthetic'),sc=build_scenario(c);rt=[];
 else,c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));end
 for j=1:10
  if doneIntegration(ds,j),continue;end
  seed=82000+100*ds+j;
  if strcmp(datasets{ds},'synthetic'),geo=precompute_route(sc,c,routes(ds),seed);else,geo=precompute_route_osm(sc,rt,c,routes(ds),seed);end
  old=simulate_paper_handover(geo,sc,c,P.phy,16,true);fixed=simulate_paper_handover_target(geo,sc,c,P.phy,16,true);
  dist=simulate_route(geo,sc,c,P.phy,'DIST',16,0,true);po=poor_link_metrics(old.rec.segments);pd=poor_link_metrics(dist.rec.segments);
  assert(abs(fixed.connectedTime+fixed.Tint-fixed.T)<1e-7);
  checked=poor_link_metrics(fixed.rec.segments);assert(abs(checked.longestPoorOrInterruptedSeconds-fixed.longestPoorOrInterruptedSeconds)<1e-9);
  row=struct('dataset',string(datasets{ds}),'route',routes(ds),'seed',seed,'oldBER',old.meanBER,'newBER',fixed.meanBER, ...
   'oldThroughput',old.thr,'newThroughput',fixed.thr,'oldLongestPoor',po.longestPoorOrInterruptedSeconds, ...
   'newLongestPoor',fixed.longestPoorOrInterruptedSeconds,'distanceLongestPoor',pd.longestPoorOrInterruptedSeconds, ...
   'primaryHandovers',sum(fixed.eventReasons==1),'recoveryHandovers',sum(fixed.eventReasons==2), ...
   'newHandovers',fixed.nHO,'distanceHandovers',dist.nHO,'newPingpong',fixed.pingpong);
  if isempty(integrationRows),integrationRows=row;else,integrationRows(end+1)=row;end %#ok<SAGROW>
  doneIntegration(ds,j)=true;save(checkpoint,'primitiveRows','integrationRows','donePrimitive','doneIntegration','revision','cfg');
  fprintf('TARGET_VALIDATION integration %s %d/10 BER old %.3g new %.3g, %.1fs\n',datasets{ds},j,row.oldBER,row.newBER,toc(timer));
 end
end
primitive=struct2table(primitiveRows);integration=struct2table(integrationRows);
primitivePassed=mean(primitive.correct)>=gates.minimumCorrectRecovery && mean(primitive.wrongTarget)<=gates.maximumWrongTargetRate;
integrationPassed=true;
for ds=1:4
 mask=integration.dataset==datasets{ds} & integration.route==routes(ds);
 integrationPassed=integrationPassed && mean(integration.newBER(mask)-integration.oldBER(mask))<=gates.maximumNewBERIncrease ...
  && mean(integration.newThroughput(mask)-integration.oldThroughput(mask))>=gates.minimumThroughputDifference ...
  && mean(integration.newThroughput(mask)<integration.oldThroughput(mask)-.5)<=gates.maximumMaterialRegressionFraction ...
  && mean(integration.newHandovers(mask)-integration.distanceHandovers(mask))<=gates.maximumExtraHandovers;
end
unexplained=integration.newLongestPoor>gates.maximumUnexplainedPoorSpell & integration.distanceLongestPoor<gates.maximumUnexplainedPoorSpell;
integrationPassed=integrationPassed && ~any(unexplained);
integrationPassed=integrationPassed && mean(integration.newPingpong>0)<=gates.maximumPingpongCaseRate;
integrationPassed=integrationPassed && mean(integration.newBER)<=mean(integration.oldBER) ...
 && mean(integration.newThroughput)>=mean(integration.oldThroughput);
unitPassed=runChecks(root);passed=primitivePassed && integrationPassed && unitPassed;
metadata=struct('scope','Original six-state equations unchanged; guard and Algorithm-1 recovery are explicit engineering additions', ...
 'primitiveSeedsFormula','81000+100*geometry+index','integrationSeedsFormula','82000+100*routeFamily+index', ...
 'primitiveCasesArePaired',true,'originalCoreRevision',paper_revision(root),'implementationRevision',revision);
writetable(primitive,fullfile(out,'primitive_cases.csv'));writetable(integration,fullfile(out,'heldout_route_cases.csv'));
save(fullfile(out,'validation.mat'),'cfg','revision','primitive','integration','gates','primitivePassed','integrationPassed','unitPassed','passed','metadata');
fprintf('TARGET_VALIDATION_COMPLETE passed=%d, %d primitive cases correct=%.5f wrong=%.5f, %d independent route cases\n',passed,height(primitive),mean(primitive.correct),mean(primitive.wrongTarget),height(integration));
disp(integration);

function ok=runChecks(root)
run(fullfile(root,'tests','test_core.m'));run(fullfile(root,'tests','test_paper_block.m'));
run(fullfile(root,'tests','test_six_global.m'));run(fullfile(root,'tests','test_paper_reconstruction.m'));
run(fullfile(root,'tests','test_target_policy.m'));ok=true;
end
