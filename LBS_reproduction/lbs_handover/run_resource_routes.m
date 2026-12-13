%RUN_RESOURCE_ROUTES Validation-gated frame-aware benchmarks and ablations.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_resource_config();revision=resource_revision(root);nMC=20;Ks=cfg.TTTlist;
V=load(fullfile(root,'results_resource_ablation','validation','validation.mat'));
assert(V.passed && V.unitGroups==58 && height(V.integration)==96 && isequal(V.revision,revision),'Matching frame validation required');
dataset=getenv('LBS_RESOURCE_DATASET');assert(ismember(dataset,{'synthetic','osm'}));
routes=str2double(regexp(getenv('LBS_RESOURCE_ROUTES'),'\d+','match'));
assert(isequal(routes,1:3) || isequal(routes,4:6));
methods={'A3_1dB','A3_3dB','DIST','original','aligned','motion','recovery','full'};
required=false(8,numel(Ks));required([1 2 3 4 8],:)=true;required(5:7,Ks==16)=true;
c=cfg;
if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
else,sc=build_scenario(c);rt=[];end
B=load(fullfile(root,'results_target_repair','full_routes',dataset,'all_results.mat'),'records','revision');
assert(isequal(B.revision,target_revision(root)));
out=fullfile(root,'results_resource_ablation','workers',[dataset '_routes' sprintf('%d',routes)]);if ~exist(out,'dir'),mkdir(out);end
file=fullfile(out,'checkpoint.mat');records=cell(8,numel(Ks),6,nMC);completed=false(6,nMC);traces=cell(8,6);
if exist(file,'file')
 C=load(file);assert(isequal(C.revision,revision) && isequal(C.c,c) && isequal(C.routes,routes));records=C.records;completed=C.completed;traces=C.traces;
end
P=load(fullfile(root,'results','L3_phy_lut.mat'));timer=tic;newEvaluations=0;
for route=routes
 for j=1:nMC
  if completed(route,j),continue;end
  seed=40000+100*route+j;
  if strcmp(dataset,'osm'),geo=precompute_route_osm(sc,rt,c,route,seed);else,geo=precompute_route(sc,c,route,seed);end
  geo=prepare_resource_scene(geo,sc);
  for method=1:numel(methods)
   for k=find(required(method,:))
    keep=Ks(k)==16 && method>=4 && ((route==6 && j==1) || (strcmp(dataset,'synthetic') && route==5 && j==10) || (strcmp(dataset,'osm') && route==2 && j==16));
    r=evaluate_resource_method(geo,sc,c,P.phy,methods{method},Ks(k),keep);newEvaluations=newEvaluations+1;
    if keep,traces{method,route}=r;r=rmfield(r,'rec');end
    assert(all(isfinite([r.resources.throughputMbps r.resources.BER])) && abs(r.connectedTime+r.Tint-r.T)<1e-7);
    if route==routes(1) && j==1 && Ks(k)==16 && ismember(method,[3 4 8])
     previousMethod=method;if method==8,previousMethod=5;end
     check=rmfield(r,{'resources','resourceMethod','resourceConfig'});
     assert(isequaln(check,B.records{previousMethod,k,route,j}),'Existing sensing policy changed');
    end
    records{method,k,route,j}=r;
   end
  end
  completed(route,j)=true;save(file,'records','completed','traces','revision','c','routes','Ks','methods','required');
  fprintf('RESOURCE_ROUTES %s routes=%s route=%d scene=%d/20 completed=%d/60 evalsThisRun=%d elapsed=%.1fs\n',dataset,sprintf('%d',routes),route,j,sum(completed,'all'),newEvaluations,toc(timer));
 end
end
assert(all(completed(routes,:),'all'));fprintf('RESOURCE_WORKER_COMPLETE %s routes=%s\n',dataset,sprintf('%d',routes));
