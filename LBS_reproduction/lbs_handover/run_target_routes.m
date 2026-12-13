%RUN_TARGET_ROUTES Validation-gated disjoint full-route workers.
% Optional env: LBS_TARGET_DATASET, LBS_TARGET_ROUTES='1,2,3', LBS_TARGET_NMC.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_target_config();revision=target_revision(root);nMC=20;
if ~isempty(getenv('LBS_TARGET_NMC')),nMC=str2double(getenv('LBS_TARGET_NMC'));end
assert(nMC>=1 && nMC<=20 && nMC==fix(nMC));cfg.nMC=nMC;
V=load(fullfile(root,'results_target_repair','validation','validation.mat'));
assert(V.passed && height(V.primitive)>=480 && height(V.integration)>=40 && isequal(V.revision,revision),'lbs:TargetValidationRequired','Run matching independent target-policy validation first');
datasets={'synthetic','osm'};if ~isempty(getenv('LBS_TARGET_DATASET')),datasets={getenv('LBS_TARGET_DATASET')};end
assert(all(ismember(datasets,{'synthetic','osm'})));routes=1:6;
if ~isempty(getenv('LBS_TARGET_ROUTES')),routes=str2double(regexp(getenv('LBS_TARGET_ROUTES'),'\d+','match'));end
assert(~isempty(routes) && all(ismember(routes,1:6)) && numel(unique(routes))==numel(routes));
P=load(fullfile(root,'results','L3_phy_lut.mat'));Ks=cfg.TTTlist;
for ds=1:numel(datasets)
 dataset=datasets{ds};c=cfg;
 if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
 else,sc=build_scenario(c);rt=[];end
 B=load(fullfile(root,'results_original_reference','routes',[dataset '_nmc20'],'checkpoint.mat'));
 assert(isequal(B.revision,paper_revision(root)) && all(B.completed,'all'));
 oldCfg=B.c;oldCfg.nMC=nMC;assert(isequal(rmfield(c,'target'),oldCfg),'Physical/filter configuration differs from paired previous experiment');
 out=fullfile(root,'results_target_repair','route_workers',sprintf('%s_routes%s_nmc%d',dataset,sprintf('%d',routes),nMC));if ~exist(out,'dir'),mkdir(out);end
 checkpoint=fullfile(out,'checkpoint.mat');records=cell(numel(Ks),6,nMC);completed=false(6,nMC);traces=cell(6,1);
 if exist(checkpoint,'file')
  C=load(checkpoint);assert(isequal(C.revision,revision) && isequal(C.c,c) && isequal(C.routes,routes));records=C.records;completed=C.completed;traces=C.traces;
 end
 timer=tic;
 for route=routes
  for j=1:nMC
   if completed(route,j),continue;end
   seed=40000+100*route+j;
   if strcmp(dataset,'osm'),geo=precompute_route_osm(sc,rt,c,route,seed);else,geo=precompute_route(sc,c,route,seed);end
   if route==routes(1) && j==1
    check=simulate_route(geo,sc,c,P.phy,'DIST',16,0,false);assert(isequaln(check,B.records{3,find(Ks==16),route,j}),'Baseline fresh-scene mismatch');
   end
   for k=1:numel(Ks)
    keep=Ks(k)==16 && ((route==6 && j==1) || (strcmp(dataset,'synthetic') && route==5 && j==10) || (strcmp(dataset,'osm') && route==2 && j==16));
    r=simulate_paper_handover_target(geo,sc,c,P.phy,Ks(k),keep);
    assert(all(isfinite([r.meanBER r.thr r.rate r.intPct r.longestPoorOrInterruptedSeconds])) && abs(r.connectedTime+r.Tint-r.T)<1e-7);
    if keep,traces{route}=r;r=rmfield(r,'rec');end
    records{k,route,j}=r;
   end
   completed(route,j)=true;
   save(checkpoint,'records','completed','traces','revision','c','routes','Ks');
   if mod(j,5)==0 || j==nMC
    fprintf('TARGET_FULL_ROUTES %s routes=%s route=%d seed=%d/%d scenes=%d, %.1fs\n',dataset,sprintf('%d',routes),route,j,nMC,sum(completed,'all'),toc(timer));
   end
  end
 end
 assert(all(completed(routes,:),'all'));fprintf('TARGET_ROUTE_WORKER_COMPLETE %s routes=%s\n',dataset,sprintf('%d',routes));
end
