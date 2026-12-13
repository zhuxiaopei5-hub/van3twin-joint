%RUN_THROUGHPUT_ROUTES Paired resource/PHY replay on all previously frozen routes.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=throughput_audit_config();revision=throughput_revision(root);bank=load_throughput_bank(root);
V=load(fullfile(root,'results_throughput_alignment','validation','validation.mat'));
assert(V.passed && V.newUnitGroups==14 && height(V.integration)==1440 && isequal(V.revision,revision));
dataset=getenv('LBS_TP_DATASET');routes=str2double(regexp(getenv('LBS_TP_ROUTES'),'\d+','match'));
assert(ismember(dataset,{'synthetic','osm'}) && (isequal(routes,1:3) || isequal(routes,4:6)));
c=cfg;if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
else,sc=build_scenario(c);rt=[];end
P=load(fullfile(root,'results','L3_phy_lut.mat'));B=load(fullfile(root,'results_resource_ablation','full_routes',dataset,'all_results.mat'),'records','revision');
assert(isequal(B.revision,resource_revision(root)));
methods={'A3_1dB','A3_3dB','DIST','original','full'};oldIndices=[1 2 3 4 8];Ks=cfg.TTTlist;profiles=throughput_profiles(cfg);
fields={'BER','throughputMbps','capacityMbps','BLER','correctBitRateMbps','onDurationNormalizedMbps', ...
 'windowNormalizedMbps','transmissionAirTimeRateMbps','scheduledBits','attemptedBits','deliveredBits','crcLostBits', ...
 'interruptionLostBits','wallTime','dataAirTime','transmittedDSlots','transmittedSBlocks','codedBitCapacityMbps','ssbOverlapBlocks'};
metrics=nan(5,6,6,20,24,numel(fields));completed=false(6,20);referenceChecks=0;traces=cell(5,6);
out=fullfile(root,'results_throughput_alignment','workers',[dataset '_routes' sprintf('%d',routes)]);if ~exist(out,'dir'),mkdir(out);end
file=fullfile(out,'checkpoint.mat');
if exist(file,'file'),C=load(file);assert(isequal(C.revision,revision) && isequal(C.c,c) && isequal(C.routes,routes));metrics=C.metrics;completed=C.completed;referenceChecks=C.referenceChecks;traces=C.traces;end
timer=tic;
for route=routes,for j=1:20
 if completed(route,j),continue;end
 seed=40000+100*route+j;if strcmp(dataset,'osm'),geo=precompute_route_osm(sc,rt,c,route,seed);else,geo=precompute_route(sc,c,route,seed);end
 geo=prepare_resource_scene(geo,sc);
 for method=1:5,for k=1:6
  r=evaluate_resource_method(geo,sc,c,P.phy,methods{method},Ks(k),true);
  previous=rmfield(r,'rec');assert(isequaln(previous,B.records{oldIndices(method),k,route,j}),'Previously frozen reference differs');
  referenceChecks=referenceChecks+1;
  for profile=1:24
   m=account_throughput_profile(r.rec.segments,c,profiles(profile),bank);
   if profiles(profile).isPriorReference,assert(abs(m.throughputMbps-r.resources(1).throughputMbps)<1e-7 && abs(m.BER-r.resources(1).BER)<1e-10);end
   for f=1:numel(fields),metrics(method,k,route,j,profile,f)=m.(fields{f});end
  end
  if route==6 && j==1 && Ks(k)==16,traces{method,route}=r;end
 end,end
 completed(route,j)=true;save(file,'metrics','completed','referenceChecks','traces','revision','c','routes','Ks','methods','profiles','fields');
 fprintf('THROUGHPUT_ROUTES %s shard=%s route=%d scene=%d/20 complete=%d/60 eventRuns=%d profileRows=%d elapsed=%.1fs\n', ...
  dataset,sprintf('%d',routes),route,j,sum(completed,'all'),referenceChecks,referenceChecks*24,toc(timer));
end,end
assert(all(completed(routes,:),'all') && referenceChecks==1800);
fprintf('THROUGHPUT_ROUTE_WORKER_COMPLETE %s routes=%s eventRuns=%d profileRows=%d\n',dataset,sprintf('%d',routes),referenceChecks,referenceChecks*24);
