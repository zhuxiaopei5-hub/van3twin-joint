%RUN_PAPER_ROUTES Frozen original-equation six-route paired experiment.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
 fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
revision=paper_revision(root);cfg=paper_repro_config();nMC=20;
if ~isempty(getenv('LBS_PAPER_NMC')),nMC=str2double(getenv('LBS_PAPER_NMC'));end
assert(nMC>=1 && nMC<=20 && nMC==fix(nMC));cfg.nMC=nMC;
V=load(fullfile(root,'results_original_reference','validation_nseeds20','validation.mat'));
assert(V.passed && V.nSeeds>=20 && isequal(V.revision,revision),'lbs:OriginalValidationRequired','Run matching final original-model validation');
P=load(fullfile(root,'results','L3_phy_lut.mat'));phy=P.phy;
datasets={'osm','synthetic'};Ks=cfg.TTTlist;algs={'A3 1dB','A3 3dB','Distance','Printed six-state, reconstructed local axes'};
allRows=struct([]);comparison=table();
for ds=1:numel(datasets)
 dataset=datasets{ds};c=cfg;
 if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
 else,sc=build_scenario(c);rt=[];end
 % Baseline scenes and all their implementation files are unchanged. Reuse
 % the completed paired controls, with an exact fresh-scene check below.
 B=load(fullfile(root,'results_six_routes',sprintf('%s_nmc20',dataset),'checkpoint.mat'));
 assert(isequal(B.revision,six_revision(root)) && all(B.completed,'all'),'Baseline checkpoint stale/incomplete');
 physics=c;physics=rmfield(physics,'paper');oldPhysics=rmfield(B.c,'paper');oldPhysics.nMC=nMC;
 assert(isequal(physics,oldPhysics),'Baseline scene configuration differs');
 out=fullfile(root,'results_original_reference','routes',sprintf('%s_nmc%d',dataset,nMC));if ~exist(out,'dir'),mkdir(out);end
 checkpoint=fullfile(out,'checkpoint.mat');records=B.records(:,:,:,1:nMC);records(4,:,:,:)={[]};completed=false(6,nMC);trace=[];
 if exist(checkpoint,'file')
  C=load(checkpoint);assert(isequal(C.revision,revision) && isequal(C.c,c),'Original checkpoint stale');
  records=C.records;completed=C.completed;trace=C.trace;
 end
 timer=tic;
 for route=1:6
  for m=1:nMC
   if completed(route,m),continue;end
   seed=40000+100*route+m;
   if strcmp(dataset,'osm'),geo=precompute_route_osm(sc,rt,c,route,seed);else,geo=precompute_route(sc,c,route,seed);end
   if route==1 && m==1
    fresh=simulate_route(geo,sc,c,phy,'DIST',16,0,false);old=B.records{3,find(Ks==16),1,1};
    assert(isequaln(fresh,old),'Reused baseline fails exact fresh-scene comparison');
   end
   for k=1:numel(Ks)
    keep=route==6 && m==1 && Ks(k)==16;r=simulate_paper_handover(geo,sc,c,phy,Ks(k),keep);
    assert(all(isfinite([r.rate r.intPct r.meanBER r.thr])) && abs(r.connectedTime+r.Tint-r.T)<1e-7);
    if keep,trace=r;r=rmfield(r,'rec');end
    records{4,k,route,m}=r;
   end
   completed(route,m)=true;
   if mod(m,5)==0 || m==nMC
    save(checkpoint,'records','completed','trace','revision','c','algs','Ks');
    fprintf('ORIGINAL_ROUTES %s route %d seed %d/%d, %d/%d scenes, %.1fs\n',dataset,route,m,nMC,sum(completed,'all'),numel(completed),toc(timer));
   end
  end
 end
 M=struct('rate',zeros(4,6),'intPct',zeros(4,6),'ber',zeros(4,6),'thr',zeros(4,6),'berOut2',zeros(4,6),'berOut3',zeros(4,6),'losOut',zeros(4,6));
 for a=1:4,for k=1:numel(Ks)
  values=zeros(6*nMC,7);q=0;
  for route=1:6,for m=1:nMC
   r=records{a,k,route,m};q=q+1;values(q,:)=[r.rate r.intPct r.meanBER r.thr r.berOut2 r.berOut3 r.losOut];
   originalFraction=NaN;guards=NaN;if a==4,originalFraction=r.originalActiveObservations/r.observations;guards=r.domainGuardObservations;end
   row=struct('dataset',string(dataset),'algorithm',string(algs{a}),'K',Ks(k),'route',route,'seed',40000+100*route+m, ...
    'duration',r.T,'handovers',r.nHO,'rate',r.rate,'interruptionPercent',r.intPct,'meanBER',r.meanBER, ...
    'throughputMbps',r.thr,'outageBER1e2',r.berOut2,'outageBER1e3',r.berOut3,'outageLoS',r.losOut, ...
    'originalActiveFraction',originalFraction,'domainGuardObservations',guards);
   if isempty(allRows),allRows=row;else,allRows(end+1)=row;end %#ok<SAGROW>
  end,end
  avg=mean(values,1);M.rate(a,k)=avg(1);M.intPct(a,k)=avg(2);M.ber(a,k)=avg(3);M.thr(a,k)=avg(4);M.berOut2(a,k)=avg(5);M.berOut3(a,k)=avg(6);M.losOut(a,k)=avg(7);
 end,end
 metadata=reproduction_metadata(c);metadata.probabilityModel='Printed six-state equations; explicit missing-parameter and local-frame reconstruction';
 metadata.implementationRevision=revision;metadata.controlCheckpoint=B.revision;metadata.validation=V.metadata;
 save(fullfile(out,'all_results.mat'),'c','sc','records','trace','revision','M','metadata','Ks','algs');
 writetable(array2table(M.ber,'RowNames',algs,'VariableNames',cellstr(compose('K_%d',Ks))),fullfile(out,'table_ber.csv'),'WriteRowNames',true);
 targets=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');
 mapping={'BER','ber',1;'handoverRate','rate',1;'interruptionPercent','intPct',1; ...
  'throughputMbps','thr',1;'outageLoSPercent','losOut',100;'outageBER1e2Percent','berOut2',100;'outageBER1e3Percent','berOut3',100};
 names=["A3_1dB" "A3_3dB" "DIST" "PROB"];
 for metric=1:size(mapping,1),for a=1:4,for k=1:numel(Ks)
  selected=targets.metric==mapping{metric,1} & targets.algorithm==names(a) & targets.K==Ks(k);assert(sum(selected)==1);
  paper=targets.value(selected);observed=M.(mapping{metric,2})(a,k)*mapping{metric,3};
  comparison=[comparison;table(string(dataset),string(mapping{metric,1}),names(a),Ks(k),paper,observed, ...
   observed-paper,targets.method(selected),'VariableNames',{'dataset','metric','algorithm','K','paperTarget','reconstruction','difference','targetMethod'})]; %#ok<AGROW>
 end,end,end
 fprintf('ORIGINAL_DATASET_COMPLETE %s: %d new six-state evaluations; baseline controls reused and checked\n',dataset,6*nMC*numel(Ks));
end
out=fullfile(root,'results_original_reference','routes');metrics=struct2table(allRows);
writetable(metrics,fullfile(out,'per_scene_metrics.csv'));writetable(comparison,fullfile(out,'paper_comparison.csv'));
fprintf('ORIGINAL_FULL_ROUTES_COMPLETE: %d new original-equation evaluations, %d paired metric records\n',2*6*nMC*numel(Ks),height(metrics));
