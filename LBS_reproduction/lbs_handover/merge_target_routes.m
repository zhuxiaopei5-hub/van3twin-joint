%MERGE_TARGET_ROUTES Paired summary after disjoint validated full-route runs.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'));
revision=target_revision(root);cfg=paper_target_config();nMC=20;Ks=cfg.TTTlist;
out=fullfile(root,'results_target_repair','full_routes');if ~exist(out,'dir'),mkdir(out);end
rows=struct([]);paired=table();summary=struct();labels={'A3 1dB','A3 3dB','DIST','Previous printed model','Guarded printed core + DTC'};
V=load(fullfile(root,'results_target_repair','validation','validation.mat'));assert(V.passed && isequal(V.revision,revision));
for dataset={'synthetic','osm'}
 name=dataset{1};B=load(fullfile(root,'results_original_reference','routes',[name '_nmc20'],'checkpoint.mat'));
 records=cell(5,numel(Ks),6,nMC);records(1:4,:,:,:)=B.records;completed=false(6,nMC);traces=cell(6,1);c=[];
 for owned={'123','456'}
  file=fullfile(root,'results_target_repair','route_workers',[name '_routes' owned{1} '_nmc20'],'checkpoint.mat');C=load(file);
  assert(isequal(C.revision,revision) && all(C.completed(C.routes,:),'all') && ~any(completed(C.routes,:),'all'));
  if isempty(c),c=C.c;else,assert(isequal(c,C.c));end
  for route=C.routes
   for k=1:numel(Ks),for j=1:nMC,records{5,k,route,j}=C.records{k,route,j};end,end
   if ~isempty(C.traces{route}),traces{route}=C.traces{route};end
  end
  completed(C.routes,:)=true;
 end
 assert(all(completed,'all'));M=struct('BER',zeros(5,6),'throughputMbps',zeros(5,6),'interruptionPercent',zeros(5,6),'rate',zeros(5,6),'poorSeconds',zeros(5,6));
 for a=1:5,for k=1:numel(Ks)
  values=zeros(6*nMC,5);q=0;
  for route=1:6,for j=1:nMC
   r=records{a,k,route,j};q=q+1;poor=r.berOut2*r.connectedTime;values(q,:)=[r.meanBER r.thr r.intPct r.rate poor];
   longest=NaN;primary=NaN;recovery=NaN;if a==5,longest=r.longestPoorOrInterruptedSeconds;primary=sum(r.eventReasons==1);recovery=sum(r.eventReasons==2);end
   row=struct('dataset',string(name),'algorithm',string(labels{a}),'route',route,'seed',40000+100*route+j,'K',Ks(k), ...
    'duration',r.T,'BER',r.meanBER,'throughputMbps',r.thr,'interruptionPercent',r.intPct,'rate',r.rate,'handovers',r.nHO, ...
    'poorConnectedSeconds',poor,'longestPoorOrInterruptedSeconds',longest,'primaryHandovers',primary,'recoveryHandovers',recovery);
   if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
  end,end
  avg=mean(values,1);M.BER(a,k)=avg(1);M.throughputMbps(a,k)=avg(2);M.interruptionPercent(a,k)=avg(3);M.rate(a,k)=avg(4);M.poorSeconds(a,k)=avg(5);
 end,end
 for control=[4 3],for field={'meanBER','thr','intPct'}
  A=zeros(6,nMC);D=A;
  for route=1:6,for j=1:nMC,A(route,j)=records{5,Ks==16,route,j}.(field{1});D(route,j)=records{control,Ks==16,route,j}.(field{1});end,end
  delta=A-D;stream=RandStream('mt19937ar','Seed',73000);boot=zeros(2000,1);
  for b=1:numel(boot)
   means=zeros(6,1);for route=1:6,means(route)=mean(delta(route,randi(stream,nMC,1,nMC)));end
   boot(b)=mean(means);
  end
  boot=sort(boot);paired=[paired;table(string(name),string(labels{control}),string(field{1}),mean(A,'all'),mean(D,'all'),mean(delta,'all'),boot(50),boot(1950), ...
   'VariableNames',{'dataset','control','metric','newMean','controlMean','difference','ciLow','ciHigh'})]; %#ok<AGROW>
 end,end
 k=find(Ks==16);rNew=records(5,k,:,:);rNew=[rNew{:}];
 s=struct('newBER',M.BER(5,k),'oldBER',M.BER(4,k),'distanceBER',M.BER(3,k),'newThroughput',M.throughputMbps(5,k), ...
  'oldThroughput',M.throughputMbps(4,k),'distanceThroughput',M.throughputMbps(3,k),'newPoorSeconds',M.poorSeconds(5,k), ...
  'oldPoorSeconds',M.poorSeconds(4,k),'distancePoorSeconds',M.poorSeconds(3,k),'newInterruptionPercent',M.interruptionPercent(5,k), ...
  'oldInterruptionPercent',M.interruptionPercent(4,k),'longestPoorSpell',max([rNew.longestPoorOrInterruptedSeconds]), ...
  'primaryHandovers',sum(arrayfun(@(r)sum(r.eventReasons==1),rNew)), ...
  'recoveryHandovers',sum(arrayfun(@(r)sum(r.eventReasons==2),rNew)),'route6Handovers',traces{6}.nHO);
 summary.(name)=s;metadata=struct('scope','Original six-state core; explicit observed-motion guard and paper-DTC recovery; not unmodified Algorithm 2', ...
  'implementationRevision',revision,'validation',V.metadata,'oldReferenceRevision',B.revision);
 folder=fullfile(out,name);if ~exist(folder,'dir'),mkdir(folder);end
 save(fullfile(folder,'all_results.mat'),'records','M','c','Ks','labels','traces','metadata','revision');
 fprintf('TARGET_DATASET_COMPLETE %s K16: BER old %.6g new %.6g DIST %.6g; Mbps old %.3f new %.3f; primary=%d DTC=%d\n', ...
  name,s.oldBER,s.newBER,s.distanceBER,s.oldThroughput,s.newThroughput,s.primaryHandovers,s.recoveryHandovers);
end
metrics=struct2table(rows);writetable(metrics,fullfile(out,'per_scene_metrics.csv'));writetable(paired,fullfile(out,'paired_k16_summary.csv'));
summary.validationPassed=V.passed;summary.newEvaluations=1440;summary.pairedRecords=height(metrics);summary.paired=table2struct(paired);
fid=fopen(fullfile(out,'summary.json'),'w');fprintf(fid,'%s\n',jsonencode(summary,PrettyPrint=true));fclose(fid);disp(paired);
fprintf('TARGET_FULL_ROUTES_COMPLETE: 1440 new evaluations, %d paired records\n',height(metrics));
