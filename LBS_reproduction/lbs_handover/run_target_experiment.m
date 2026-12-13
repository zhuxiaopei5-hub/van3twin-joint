%RUN_TARGET_EXPERIMENT Serial entry point using the same disjoint checkpoints.
% Run run_target_validation first; workers refuse a stale or failed gate.
root=fileparts(mfilename('fullpath'));
savedTargetDataset=getenv('LBS_TARGET_DATASET');savedTargetRoutes=getenv('LBS_TARGET_ROUTES');savedTargetNMC=getenv('LBS_TARGET_NMC');
restoreTargetEnvironment=onCleanup(@()restoreEnvironment(savedTargetDataset,savedTargetRoutes,savedTargetNMC)); %#ok<NASGU>
try
 setenv('LBS_TARGET_DATASET','');setenv('LBS_TARGET_NMC','20');
 for targetPartition={'1,2,3','4,5,6'}
  setenv('LBS_TARGET_ROUTES',targetPartition{1});run(fullfile(root,'run_target_routes.m'));
 end
 run(fullfile(root,'merge_target_routes.m'));run(fullfile(root,'plot_target_results.m'));
catch targetExperimentError
 clear restoreTargetEnvironment;
 rethrow(targetExperimentError);
end
clear restoreTargetEnvironment;

function restoreEnvironment(dataset,routes,nMC)
setenv('LBS_TARGET_DATASET',dataset);setenv('LBS_TARGET_ROUTES',routes);setenv('LBS_TARGET_NMC',nMC);
end
