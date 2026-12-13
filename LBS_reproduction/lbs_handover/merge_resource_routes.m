%MERGE_RESOURCE_ROUTES Paired results, incremental ablations and paper targets.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'));
revision=resource_revision(root);cfg=paper_resource_config();Ks=cfg.TTTlist;
V=load(fullfile(root,'results_resource_ablation','validation','validation.mat'));assert(V.passed && isequal(V.revision,revision));
methods={'A3_1dB','A3_3dB','DIST','original','aligned','motion','recovery','full'};
profiles={'figure_pdsch','on_duration_upper','always_active_upper'};rows=struct([]);pairedRows=struct([]);summary=struct();
out=fullfile(root,'results_resource_ablation','full_routes');if ~exist(out,'dir'),mkdir(out);end
paper=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');comparisonRows=struct([]);
for dataset={'synthetic','osm'}
 name=dataset{1};records=cell(8,numel(Ks),6,20);traces=cell(8,6);completed=false(6,20);c=[];
 for shard={'123','456'}
  C=load(fullfile(root,'results_resource_ablation','workers',[name '_routes' shard{1}],'checkpoint.mat'));
  assert(isequal(C.revision,revision) && all(C.completed(C.routes,:),'all') && ~any(completed(C.routes,:),'all'));
  if isempty(c),c=C.c;else,assert(isequal(c,C.c));end
  records(:,:,C.routes,:)=C.records(:,:,C.routes,:);traces(:,C.routes)=C.traces(:,C.routes);completed(C.routes,:)=true;required=C.required;
 end
 assert(all(completed,'all'));averages=nan(8,numel(Ks),3,9);
 for method=1:8,for k=find(required(method,:))
  for profile=1:3
   values=zeros(120,9);q=0;
   for route=1:6,for j=1:20
    r=records{method,k,route,j};m=r.resources(profile);q=q+1;
    values(q,:)=[m.BER m.throughputMbps r.rate r.intPct m.outageLoSPercent m.outageBER1e2Percent m.outageBER1e3Percent r.nHO r.pingpong];
    row=struct('dataset',string(name),'method',string(methods{method}),'profile',string(profiles{profile}), ...
     'isUpperBound',profile>1,'K',Ks(k),'route',route,'seed',40000+100*route+j,'BER',m.BER,'throughputMbps',m.throughputMbps, ...
     'capacityMbps',m.capacityMbps,'wallInterruptionPercent',r.intPct,'handoverRate',r.rate,'handovers',r.nHO,'pingpong',r.pingpong, ...
     'scheduledDataSlots',m.scheduledDataSlots,'transmittedSlots',m.transmittedSlots,'lostDataSlots',m.lostDataSlots, ...
     'deliveredBits',m.deliveredBits,'crcLostBits',m.crcLostBits,'interruptionLostBits',m.interruptionLostBits, ...
     'outageLoSPercent',m.outageLoSPercent,'outageBER1e2Percent',m.outageBER1e2Percent,'outageBER1e3Percent',m.outageBER1e3Percent, ...
     'continuousCounterpartThroughputMbps',r.thr,'timeWeightedConnectedBER',r.meanBER);
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
   end,end
   averages(method,k,profile,:)=mean(values,1);
  end
 end,end
 % Confidence intervals use the same scenes, stratified by physical route.
 comparisons=[4 5;5 6;6 7;7 8;3 4;3 8];stages={'direction_mapping','motion_guard','distance_recovery','turn_commitment','original_vs_distance','full_vs_distance'};
 for pair=1:size(comparisons,1)
  a=comparisons(pair,1);b=comparisons(pair,2);A=zeros(6,20,3);B=A;
  for route=1:6,for j=1:20
   ra=records{a,Ks==16,route,j};rb=records{b,Ks==16,route,j};
   A(route,j,:)=[ra.resources(1).BER ra.resources(1).throughputMbps ra.nHO];B(route,j,:)=[rb.resources(1).BER rb.resources(1).throughputMbps rb.nHO];
  end,end
  delta=B-A;stream=RandStream('mt19937ar','Seed',99501);boot=zeros(2000,3);
  for draw=1:2000
   means=zeros(6,3);for route=1:6,indices=randi(stream,20,1,20);means(route,:)=reshape(mean(delta(route,indices,:),2),1,3);end
   boot(draw,:)=mean(means,1);
  end
  boot=sort(boot,1);fields={'BER','throughputMbps','handovers'};
  for metric=1:3
   row=struct('dataset',string(name),'stage',string(stages{pair}),'fromMethod',string(methods{a}),'toMethod',string(methods{b}), ...
    'metric',string(fields{metric}),'fromMean',mean(A(:,:,metric),'all'),'toMean',mean(B(:,:,metric),'all'), ...
    'difference',mean(delta(:,:,metric),'all'),'ciLow',boot(50,metric),'ciHigh',boot(1950,metric));
   if isempty(pairedRows),pairedRows=row;else,pairedRows(end+1)=row;end %#ok<SAGROW>
  end
 end
 metricNames={'BER','throughputMbps','handoverRate','interruptionPercent','outageLoSPercent','outageBER1e2Percent','outageBER1e3Percent'};
 indices=[1 2 3 4];paperNames={'A3_1dB','A3_3dB','DIST','PROB'};
 for index=1:height(paper)
  method=indices(strcmp(paper.algorithm(index),paperNames));k=find(Ks==paper.K(index));metric=find(strcmp(paper.metric(index),metricNames));
  value=averages(method,k,1,metric);extension=NaN;if method==4,extension=averages(8,k,1,metric);end
  relative=NaN;if paper.value(index)~=0,relative=(value-paper.value(index))/paper.value(index);end
  row=struct('dataset',string(name),'metric',paper.metric(index),'paperAlgorithm',paper.algorithm(index),'implementedMethod',string(methods{method}), ...
   'K',Ks(k),'paperValue',paper.value(index),'frameAwareValue',value,'difference',value-paper.value(index),'relativeDifference',relative, ...
   'fullExtensionValue',extension,'sourceFile',paper.sourceFile(index),'sourceMethod',paper.method(index));
  if isempty(comparisonRows),comparisonRows=row;else,comparisonRows(end+1)=row;end %#ok<SAGROW>
 end
 k=find(Ks==16);stats=struct([]);
 for method=1:8
  rr=records(method,k,:,:);rr=[rr{:}];v=reshape(averages(method,k,1,:),1,9);
  entry=struct('method',methods{method},'BER',v(1),'throughputMbps',v(2),'handoverRate',v(3),'wallInterruptionPercent',v(4), ...
   'meanHandovers',v(8),'pingpongCases',sum([rr.pingpong]>0),'throughputOnDurationUpper',averages(method,k,2,2),'throughputAlwaysActiveUpper',averages(method,k,3,2));
  if isempty(stats),stats=entry;else,stats(method)=entry;end
 end
 summary.(name)=stats;folder=fullfile(out,name);if ~exist(folder,'dir'),mkdir(folder);end
 metadata=struct('scope','Literal figure PDSCH window; incremental ablations are engineering extensions','implementationRevision',revision,'validation',V.metadata);
 save(fullfile(folder,'all_results.mat'),'records','averages','methods','profiles','Ks','c','required','traces','revision','metadata');
 fprintf('RESOURCE_DATASET_COMPLETE %s: original BER %.6g thr %.4f; full BER %.6g thr %.4f; DIST BER %.6g thr %.4f Mbps\n',name,stats(4).BER,stats(4).throughputMbps,stats(8).BER,stats(8).throughputMbps,stats(3).BER,stats(3).throughputMbps);
end
metrics=struct2table(rows);paired=struct2table(pairedRows);comparison=struct2table(comparisonRows);
writetable(metrics,fullfile(out,'per_scene_metrics.csv'));writetable(paired,fullfile(out,'paired_ablation_k16.csv'));writetable(comparison,fullfile(out,'paper_comparison.csv'));
assert(height(metrics)==23760 && height(comparison)==336);
summary.settings=V.settings;summary.newEvaluations=7920;summary.metricRows=height(metrics);summary.validationPassed=V.passed;
fid=fopen(fullfile(out,'summary.json'),'w');fprintf(fid,'%s\n',jsonencode(summary,PrettyPrint=true));fclose(fid);
fprintf('RESOURCE_FULL_EXPERIMENT_COMPLETE: 7920 evaluations, %d resource-profile rows, %d paper-comparison rows\n',height(metrics),height(comparison));
