function run_margin_regressions()
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup();innovation_warmup(e);
src=fullfile(fileparts(root),'v12','experiments/pilot/v12');
% Fixed diagnostic subset chosen before the new algorithm's outcomes.
list={ 'synthetic',1,710002,'margin6';'synthetic',4,710008,'margin6';'synthetic',6,710012,'margin6'; ...
 'osm',2,710015,'margin6';'osm',5,710022,'margin6';'osm',6,710024,'margin6'; ...
 'synthetic',1,710002,'nominal';'synthetic',3,710005,'nominal';'osm',2,710015,'nominal';'synthetic',1,710002,'sensor_bias'};
out=fullfile(root,'experiments/regressions/v13');if ~exist(out,'dir'),mkdir(out);end;rows=struct([]);timer=tic;
for k=1:size(list,1)
 dataset=list{k,1};route=list{k,2};seed=list{k,3};regime=list{k,4};c=e.cfg;
 if strcmp(dataset,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);else,sc=build_scenario(c);end
 folder=fullfile(src,[dataset '_r123456']);w=load(fullfile(folder,sprintf('world_%s_route%d_seed%d.mat',regime,route,seed)),'geo');
 old=readtable(fullfile(folder,'per_scene_metrics.csv'),TextType='string');old=old(old.method=="VALUE" & old.route==route & old.seed==seed & old.regime==string(regime),:);
 r=simulate_information_handover(w.geo,sc,c,e.legacyPHY,e.profile,e.bank,'VALUE',seed);
 row=struct('dataset',string(dataset),'regime',string(regime),'route',route,'seed',seed, ...
 'oldThroughput',old.throughputMbps,'newThroughput',r.metrics.throughputMbps,'oldOutage',old.serviceOutageFraction,'newOutage',r.metrics.serviceOutageFraction, ...
 'oldBER',old.BER,'newBER',r.metrics.BER,'oldPingpong',old.pingpong,'newPingpong',r.pingpong,'rootMisses',r.deadlineMisses,'dispatchMisses',r.dispatchMisses,'probes',r.broker.neighbourRequests);
 if isempty(rows),rows=row;else,rows(end+1)=row;end
 save(fullfile(out,sprintf('%s_%s_r%d_s%d.mat',dataset,regime,route,seed)),'r','c','-v7');
 writetable(struct2table(rows),fullfile(out,'per_case.csv'));
 fprintf('MARGIN_REGRESSION %s %s r%d seed%d thr%.5f>%.5f out%.5f>%.5f BER%.5g PP%d probes%d elapsed%.1f\n',dataset,regime,route,seed,row.oldThroughput,row.newThroughput,row.oldOutage,row.newOutage,row.newBER,row.newPingpong,row.probes,toc(timer));
end
end
