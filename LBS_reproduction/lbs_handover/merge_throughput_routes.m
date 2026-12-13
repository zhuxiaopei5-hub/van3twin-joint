%MERGE_THROUGHPUT_ROUTES Report every predeclared profile, paired on fixed routes.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L3_link'));
cfg=throughput_audit_config();revision=throughput_revision(root);V=load(fullfile(root,'results_throughput_alignment','validation','validation.mat'));
assert(V.passed && isequal(V.revision,revision));
out=fullfile(root,'results_throughput_alignment','full_routes');if ~exist(out,'dir'),mkdir(out);end
paper=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');
paper=paper(ismember(paper.metric,["BER","throughputMbps"]),:);
allScene=table();meanRows=struct([]);comparisonRows=struct([]);totalEvents=0;
for dataset={'synthetic','osm'}
 name=dataset{1};metrics=[];complete=false(6,20);checks=0;
 for shard={'123','456'}
  C=load(fullfile(root,'results_throughput_alignment','workers',[name '_routes' shard{1}],'checkpoint.mat'));
  assert(isequal(C.revision,revision) && all(C.completed(C.routes,:),'all') && ~any(complete(C.routes,:),'all'));
  if isempty(metrics),metrics=nan(size(C.metrics));end
  metrics(:,:,C.routes,:,:,:)=C.metrics(:,:,C.routes,:,:,:);complete(C.routes,:)=true;checks=checks+C.referenceChecks;
 end
 assert(all(complete,'all') && all(isfinite(metrics),'all') && checks==3600);
 fields=C.fields;profiles=C.profiles;methods=C.methods;Ks=C.Ks;c=C.c;
 [im,ik,ir,ij,ip]=ndgrid(1:5,1:6,1:6,1:20,1:24);count=numel(im);
 names=string(methods);pnames=string({profiles.name});modes=string({profiles.mode});cdms=[profiles.cdmGroups];special=[profiles.specialDLSymbols];
 meta=table(repmat(string(name),count,1),reshape(names(im(:)),[],1),reshape(Ks(ik(:)),[],1),ir(:),40000+100*ir(:)+ij(:), ...
  reshape(pnames(ip(:)),[],1),reshape(modes(ip(:)),[],1),reshape(cdms(ip(:)),[],1),reshape(special(ip(:)),[],1), ...
  'VariableNames',{'dataset','method','K','route','seed','profile','windowMode','cdmGroups','specialDLSymbols'});
 T=[meta array2table(reshape(metrics,[],numel(fields)),'VariableNames',fields)];
 assert(all(abs(T.scheduledBits-T.deliveredBits-T.crcLostBits-T.interruptionLostBits)<max(1,T.scheduledBits)*1e-9));
 allScene=[allScene;T]; %#ok<AGROW>
 means=reshape(mean(mean(metrics,4),3),5,6,24,numel(fields));
 stream=RandStream('mt19937ar','Seed',150606);weights=zeros(2000,120);
 for route=1:6
  samples=randi(stream,20,2000,20);
  for draw=1:2000,weights(draw,route+6*(0:19))=accumarray(samples(draw,:)',1,[20 1])'/120;end
 end
 selected=metrics(:,:,:,:,:,[1 2 4]);flat=reshape(permute(selected,[3 4 1 2 5 6]),120,[]);
 boot=sort(reshape(weights*flat,2000,5,6,24,3),1);
 for method=1:5,for k=1:6,for p=1:24
  row=struct('dataset',string(name),'method',string(methods{method}),'K',Ks(k),'profile',string(profiles(p).name), ...
   'windowMode',string(profiles(p).mode),'cdmGroups',profiles(p).cdmGroups,'specialDLSymbols',profiles(p).specialDLSymbols,'authorConfirmed',false);
  for f=1:numel(fields),row.(fields{f})=means(method,k,p,f);end
  row.BERciLow=boot(50,method,k,p,1);row.BERciHigh=boot(1950,method,k,p,1);
  row.throughputCiLow=boot(50,method,k,p,2);row.throughputCiHigh=boot(1950,method,k,p,2);
  row.BLERciLow=boot(50,method,k,p,3);row.BLERciHigh=boot(1950,method,k,p,3);
  row.pooledThroughputMbps=sum(metrics(method,k,:,:,p,11),'all')/sum(metrics(method,k,:,:,p,14),'all')/1e6;
  if isempty(meanRows),meanRows=row;else,meanRows(end+1)=row;end %#ok<SAGROW>
 end,end,end
 for q=1:height(paper)
  lookup={'A3_1dB','A3_3dB','DIST','PROB'};method=find(strcmp(paper.algorithm(q),lookup));k=find(Ks==paper.K(q));
  f=find(strcmp(paper.metric(q),fields));
  for p=1:24
   value=means(method,k,p,f);extension=NaN;if method==4,extension=means(5,k,p,f);end
   capacity=means(method,k,p,3);
   row=struct('dataset',string(name),'paperAlgorithm',paper.algorithm(q),'method',string(methods{method}),'metric',paper.metric(q),'K',Ks(k), ...
    'profile',string(profiles(p).name),'authorConfirmed',false,'paperValue',paper.value(q),'auditValue',value, ...
    'difference',value-paper.value(q),'relativeDifference',(value-paper.value(q))/paper.value(q),'fullExtensionValue',extension, ...
    'noErrorCapacityMbps',capacity,'paperThroughputExceedsCapacity',paper.metric(q)=="throughputMbps" && paper.value(q)>capacity, ...
    'sourceFile',paper.sourceFile(q),'sourceMethod',paper.method(q));
   if isempty(comparisonRows),comparisonRows=row;else,comparisonRows(end+1)=row;end %#ok<SAGROW>
  end
 end
 folder=fullfile(out,name);if ~exist(folder,'dir'),mkdir(folder);end
 save(fullfile(folder,'all_results.mat'),'metrics','means','profiles','methods','Ks','fields','revision','c');
 totalEvents=totalEvents+checks;fprintf('THROUGHPUT_DATASET_COMPLETE %s eventFidelityChecks=%d resourceRows=%d\n',name,checks,height(T));
end
averages=struct2table(meanRows);comparison=struct2table(comparisonRows);
assert(totalEvents==7200 && height(allScene)==172800 && height(averages)==1440 && height(comparison)==2304);
writetable(allScene,fullfile(out,'per_scene_metrics.csv'));writetable(averages,fullfile(out,'profile_means.csv'));
writetable(comparison,fullfile(out,'paper_comparison.csv'));
summary=struct('validated',true,'eventReevaluations',totalEvents,'exactOldResultComparisons',totalEvents, ...
 'conditionalProfiles',24,'resourceRows',height(allScene),'paperComparisonRows',height(comparison), ...
 'scope','Fixed existing control/channel traces; independently calibrated PHY for each TBS; every profile is reported', ...
 'authorConfigurationRecovered',false,'mainK',16,'results',table2struct(averages(averages.K==16,:)));
fid=fopen(fullfile(out,'summary.json'),'w');fprintf(fid,'%s\n',jsonencode(summary,PrettyPrint=true));fclose(fid);
fprintf('THROUGHPUT_FULL_EXPERIMENT_COMPLETE eventRuns=%d profileRows=%d paperRows=%d\n',totalEvents,height(allScene),height(comparison));
