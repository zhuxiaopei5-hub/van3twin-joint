function run_throughput_experiment()
%RUN_THROUGHPUT_EXPERIMENT Resumable serial entry; each stage uses its own scope.
root=fileparts(mfilename('fullpath'));
keys={'LBS_TP_CDM','LBS_TP_PHASE','LBS_TP_DATASET','LBS_TP_ROUTES'};
previous=cellfun(@getenv,keys,'UniformOutput',false);cleanup=onCleanup(@()restoreEnv(keys,previous)); %#ok<NASGU>
for phase={'calibration','validation'}
 for groups=[2 1]
  setenv('LBS_TP_PHASE',phase{1});setenv('LBS_TP_CDM',num2str(groups));execute(fullfile(root,'run_throughput_phy.m'));
  execute(fullfile(root,'run_throughput_ssb_phy.m'));
 end
end
execute(fullfile(root,'run_throughput_validation.m'));
execute(fullfile(root,'audit_throughput_capacity.m'));
for dataset={'synthetic','osm'}
 for shard={'1,2,3','4,5,6'}
  setenv('LBS_TP_DATASET',dataset{1});setenv('LBS_TP_ROUTES',shard{1});execute(fullfile(root,'run_throughput_routes.m'));
 end
end
execute(fullfile(root,'merge_throughput_routes.m'));execute(fullfile(root,'plot_throughput_alignment.m'));
end

function execute(file)
run(file);
end

function restoreEnv(keys,values)
for j=1:numel(keys),setenv(keys{j},values{j});end
end
