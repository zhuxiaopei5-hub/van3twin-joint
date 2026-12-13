%RUN_RESOURCE_EXPERIMENT Serial, resumable entry after frame validation.
resourceRoot=fileparts(mfilename('fullpath'));
oldResourceDataset=getenv('LBS_RESOURCE_DATASET');oldResourceRoutes=getenv('LBS_RESOURCE_ROUTES');
try
 for resourceDataset={'synthetic','osm'}
  for resourceRoutes={'1,2,3','4,5,6'}
   setenv('LBS_RESOURCE_DATASET',resourceDataset{1});setenv('LBS_RESOURCE_ROUTES',resourceRoutes{1});
   run(fullfile(resourceRoot,'run_resource_routes.m'));
  end
 end
 run(fullfile(resourceRoot,'merge_resource_routes.m'));run(fullfile(resourceRoot,'plot_resource_results.m'));
catch resourceFailure
 setenv('LBS_RESOURCE_DATASET',oldResourceDataset);setenv('LBS_RESOURCE_ROUTES',oldResourceRoutes);rethrow(resourceFailure);
end
setenv('LBS_RESOURCE_DATASET',oldResourceDataset);setenv('LBS_RESOURCE_ROUTES',oldResourceRoutes);
