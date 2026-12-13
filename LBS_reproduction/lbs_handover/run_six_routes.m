%RUN_SIX_ROUTES Validation-gated six-route synthetic and OSM experiments.
% PROB6_GEOM is a declared geometric extension, not the printed reference.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
 fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
validationFile=fullfile(root,'results_six_validation','validation','validation.mat');
assert(exist(validationFile,'file')==2,'lbs:ValidationRequired','Run final six-state validation first');
V=load(validationFile,'passed','unitPassed','revision','nSeeds','stage','protocolVersion');
revision=six_revision(root);
assert(V.passed && V.unitPassed && V.nSeeds>=10 && strcmp(V.stage,'validation') && V.protocolVersion==1, ...
 'lbs:ValidationRequired','Validation gates have not passed');
assert(isequal(V.revision,revision),'lbs:StaleValidation','Implementation changed after validation');
cfg=lbs_config();
if ~isempty(getenv('LBS_NMC')),cfg.nMC=str2double(getenv('LBS_NMC'));end
assert(isfinite(cfg.nMC)&&cfg.nMC>=1&&cfg.nMC==fix(cfg.nMC),'Invalid LBS_NMC');
S=load(fullfile(root,'results','L3_phy_lut.mat'));phy=S.phy;
algs={'A3',1,'A3 1dB';'A3',3,'A3 3dB';'DIST',0,'Distance';'PROB6_GEOM',0,'Six-state geometric extension'};
Ks=cfg.TTTlist;datasetNames={'synthetic','osm'};nMC=cfg.nMC;allRows=struct([]);pairedRows=table();
for ds=1:2
 c=cfg;
 if ds==1
  sc=build_scenario(c);rt=[];
 else
  c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);
  rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
 end
 outDir=fullfile(root,'results_six_routes',sprintf('%s_nmc%d',datasetNames{ds},nMC));
 if ~exist(outDir,'dir'),mkdir(outDir);end
 checkpoint=fullfile(outDir,'checkpoint.mat');records=cell(4,numel(Ks),6,nMC);completed=false(6,nMC);trace=[];
 if exist(checkpoint,'file')
  C=load(checkpoint);assert(isequal(C.revision,revision)&&isequal(C.c,c),'Checkpoint version/config mismatch');
  records=C.records;completed=C.completed;trace=C.trace;
 end
 timer=tic;
 for route=1:6
  for m=1:nMC
   if completed(route,m),continue;end
   seed=40000+100*route+m;
   if ds==1,geo=precompute_route(sc,c,route,seed);
   else,geo=precompute_route_osm(sc,rt,c,route,seed);end
   for a=1:4
    for k=1:numel(Ks)
     keep=route==6 && m==1 && a==4 && Ks(k)==16;
     r=simulate_route(geo,sc,c,phy,algs{a,1},Ks(k),algs{a,2},keep);
     assert(all(isfinite([r.rate r.intPct r.meanBER r.thr r.berOut2])) && abs(r.connectedTime+r.Tint-r.T)<1e-7);
     if keep,trace=r;r=rmfield(r,'rec');end
     records{a,k,route,m}=r;
    end
   end
   completed(route,m)=true;
   if mod(m,5)==0 || m==nMC
    save(checkpoint,'records','completed','trace','revision','c','algs','Ks');
    fprintf('%s route %d/6 seed %d/%d (%d/%d scenes, %.1fs)\n',datasetNames{ds},route,m,nMC,sum(completed,'all'),numel(completed),toc(timer));
   end
  end
 end
 M=struct('rate',zeros(4,numel(Ks)),'intPct',zeros(4,numel(Ks)), ...
  'ber',zeros(4,numel(Ks)),'thr',zeros(4,numel(Ks)),'berOut2',zeros(4,numel(Ks)));
 for a=1:4
  for k=1:numel(Ks)
   A=zeros(6*nMC,5);q=0;
   for route=1:6
    for m=1:nMC
     r=records{a,k,route,m};q=q+1;A(q,:)=[r.rate r.intPct r.meanBER r.thr r.berOut2];
     row=struct('dataset',string(datasetNames{ds}),'route',route,'sceneSeed',40000+100*route+m, ...
      'algorithm',string(algs{a,3}),'K',Ks(k),'duration',r.T,'handovers',r.nHO, ...
      'rate',r.rate,'interruptionPercent',r.intPct,'meanBER',r.meanBER, ...
      'throughputMbps',r.thr,'outageBER1e2',r.berOut2,'pingpong',r.pingpong);
     if isempty(allRows),allRows=row;else,allRows(end+1)=row;end %#ok<SAGROW>
    end
   end
   avg=mean(A,1);M.rate(a,k)=avg(1);M.intPct(a,k)=avg(2);M.ber(a,k)=avg(3);M.thr(a,k)=avg(4);M.berOut2(a,k)=avg(5);
  end
 end
 labels=algs(:,3);T=array2table(M.ber,'RowNames',labels,'VariableNames',cellstr(compose('K_%d',Ks)));
 writetable(T,fullfile(outDir,'table_ber.csv'),'WriteRowNames',true);
 paired=pairedSummary(records,Ks,datasetNames{ds},nMC);pairedRows=[pairedRows;paired]; %#ok<AGROW>
 metadata=reproduction_metadata(c);metadata.model='Six-state geometric extension with separate causal intent';
 metadata.probabilityModel='Geometric six-component tracking; separate intent confidence and curvature posterior';
 metadata.validationFile=validationFile;metadata.implementationRevision=revision;metadata.sceneSeedFormula='40000+100*route+seedIndex';
 metadata.scope='Six routes, paired scenes; printed restricted-domain reference preserved separately';
 save(fullfile(outDir,'all_results.mat'),'c','sc','Ks','algs','M','records','trace','metadata','paired');
 plot_six_routes(Ks,M,labels,trace,datasetNames{ds},outDir);
 fprintf('%s SIX-ROUTE COMPLETE: %d scenes x 4 algorithms x %d thresholds\n',datasetNames{ds},6*nMC,numel(Ks));
end
metrics=struct2table(allRows);outRoot=fullfile(root,'results_six_routes');
writetable(metrics,fullfile(outRoot,'per_scene_metrics.csv'));writetable(pairedRows,fullfile(outRoot,'paired_k16_summary.csv'));disp(pairedRows);
fprintf('SIX_FULL_ROUTES_COMPLETE: %d paired algorithm/threshold/scene evaluations\n',height(metrics));

function T=pairedSummary(records,Ks,dataset,nMC)
k=find(Ks==16);names={'meanBER','thr','intPct'};T=table();stream=RandStream('mt19937ar','Seed',50001);
for metric=1:3
 A=zeros(6,nMC);B=zeros(6,nMC);
 for route=1:6,for m=1:nMC
  A(route,m)=records{4,k,route,m}.(names{metric});B(route,m)=records{3,k,route,m}.(names{metric});
 end,end
 D=A-B;boot=zeros(1000,1);
 for b=1:1000
  means=zeros(6,1);for route=1:6,indices=randi(stream,nMC,1,nMC);means(route)=mean(D(route,indices));end
  boot(b)=mean(means);
 end
 boot=sort(boot);T=[T;table(string(dataset),string(names{metric}),mean(A,'all'),mean(B,'all'), ...
  mean(D,'all'),boot(25),boot(975),'VariableNames',{'dataset','metric','sixStateMean','distanceMean','difference','ciLow','ciHigh'})]; %#ok<AGROW>
end
end

