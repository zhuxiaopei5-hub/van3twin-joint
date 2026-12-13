%RUN_TARGET_DEVELOPMENT Known failures only; not independent final validation.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
P=load(fullfile(root,'results','L3_phy_lut.mat'));cfg=paper_target_config();rows=struct([]);traces=cell(4,4);
datasets={'synthetic','osm','synthetic','osm'};routes=[5 2 1 6];seeds=[40510 40216 40116 40611];timer=tic;
for ds=1:4
 c=cfg;
 if strcmp(datasets{ds},'synthetic'),sc=build_scenario(c);geo=precompute_route(sc,c,routes(ds),seeds(ds));
 else,c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));geo=precompute_route_osm(sc,rt,c,routes(ds),seeds(ds));end
 for variant=1:4
  if variant==1,r=simulate_paper_handover(geo,sc,c,P.phy,16,true);name='previous_reference';
  elseif variant==4,r=simulate_route(geo,sc,c,P.phy,'DIST',16,0,true);name='DIST';
  else
   cc=c;if variant==2,cc.target.mode='aligned_only';else,cc.target.mode='guarded';end
   name=cc.target.mode;r=simulate_paper_handover_target(geo,sc,cc,P.phy,16,true);
  end
  poor=poor_link_metrics(r.rec.segments);traces{ds,variant}=r;
  row=struct('dataset',string(datasets{ds}),'route',routes(ds),'seed',seeds(ds),'variant',string(name), ...
   'BER',r.meanBER,'throughputMbps',r.thr,'handovers',r.nHO,'poorSeconds',poor.poorConnectedSeconds, ...
   'longestPoorOrInterruptedSeconds',poor.longestPoorOrInterruptedSeconds,'interruptionPercent',r.intPct);
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
  fprintf('TARGET_DEVELOPMENT %s %s BER %.5g Mbps %.3f longestPoor %.3fs (%.1fs)\n',datasets{ds},name,r.meanBER,r.thr,poor.longestPoorOrInterruptedSeconds,toc(timer));
 end
end
out=fullfile(root,'results_target_repair','development');if ~exist(out,'dir'),mkdir(out);end
T=struct2table(rows);writetable(T,fullfile(out,'known_failures.csv'));save(fullfile(out,'known_failures.mat'),'T','traces','cfg');disp(T);
fprintf('TARGET_DEVELOPMENT_COMPLETE\n');
