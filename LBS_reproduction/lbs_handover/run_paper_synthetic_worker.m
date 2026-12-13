%RUN_PAPER_SYNTHETIC_WORKER Independent route shards for the frozen experiment.
% Each worker owns a separate output directory. It never writes the main
% checkpoint; merge_paper_workers runs only after every shard is complete.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
 fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
routes=str2double(regexp(getenv('LBS_PAPER_WORKER_ROUTES'),'\d+','match'));
assert(~isempty(routes) && all(ismember(routes,1:6)) && numel(unique(routes))==numel(routes));
c=paper_repro_config();revision=paper_revision(root);nMC=20;Ks=c.TTTlist;
V=load(fullfile(root,'results_original_reference','validation_nseeds20','validation.mat'));
assert(V.passed && isequal(V.revision,revision));
B=load(fullfile(root,'results_six_routes','synthetic_nmc20','checkpoint.mat'));
assert(isequal(B.revision,six_revision(root)) && all(B.completed,'all'));
physics=rmfield(c,'paper');oldPhysics=rmfield(B.c,'paper');assert(isequal(physics,oldPhysics));
P=load(fullfile(root,'results','L3_phy_lut.mat'));sc=build_scenario(c);
algs={'A3 1dB','A3 3dB','Distance','Printed six-state, reconstructed local axes'};
folder=fullfile(root,'results_original_reference','workers',['synthetic_routes_' sprintf('%d',routes)]);
if ~exist(folder,'dir'),mkdir(folder);end
checkpoint=fullfile(folder,'checkpoint.mat');records=B.records;records(4,:,:,:)={[]};completed=false(6,nMC);trace=[];
if exist(checkpoint,'file')
 C=load(checkpoint);assert(isequal(C.revision,revision) && isequal(C.c,c) && isequal(C.routes,routes));
 records=C.records;completed=C.completed;trace=C.trace;
end
timer=tic;
for route=routes
 for m=1:nMC
  if completed(route,m),continue;end
  geo=precompute_route(sc,c,route,40000+100*route+m);
  if route==routes(1) && m==1
   r=simulate_route(geo,sc,c,P.phy,'DIST',16,0,false);assert(isequaln(r,B.records{3,find(Ks==16),route,1}));
  end
  for k=1:numel(Ks)
   keep=route==6 && m==1 && Ks(k)==16;r=simulate_paper_handover(geo,sc,c,P.phy,Ks(k),keep);
   assert(all(isfinite([r.rate r.intPct r.meanBER r.thr])) && abs(r.connectedTime+r.Tint-r.T)<1e-7);
   if keep,trace=r;r=rmfield(r,'rec');end
   records{4,k,route,m}=r;
  end
  completed(route,m)=true;
  if mod(m,5)==0 || m==nMC
   save(checkpoint,'records','completed','trace','revision','c','routes','algs','Ks');
   fprintf('ORIGINAL_SYNTHETIC_WORKER routes=%s route=%d seed=%d/20, %.1fs\n',sprintf('%d',routes),route,m,toc(timer));
  end
 end
end
assert(all(completed(routes,:),'all'));fprintf('ORIGINAL_SYNTHETIC_WORKER_COMPLETE routes=%s\n',sprintf('%d',routes));
