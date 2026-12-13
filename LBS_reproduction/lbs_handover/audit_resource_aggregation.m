%AUDIT_RESOURCE_AGGREGATION Equal-route mean versus pooled bit/time ratios.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results_resource_ablation','full_routes');rows=struct([]);
for dataset={'synthetic','osm'}
 name=dataset{1};S=load(fullfile(out,name,'all_results.mat'));
 for method=1:8,for k=find(S.required(method,:)),for profile=1:3
  bits=0;errors=0;attempted=0;seconds=0;individual=zeros(120,2);q=0;
  for route=1:6,for j=1:20
   r=S.records{method,k,route,j};m=r.resources(profile);q=q+1;
   bits=bits+m.deliveredBits;errors=errors+m.BER*m.attemptedBits;attempted=attempted+m.attemptedBits;seconds=seconds+r.T;
   individual(q,:)=[m.BER m.throughputMbps];
  end,end
  row=struct('dataset',string(name),'method',string(S.methods{method}),'profile',string(S.profiles{profile}),'K',S.Ks(k), ...
   'equalRouteMeanBER',mean(individual(:,1)),'pooledBitBER',errors/attempted, ...
   'equalRouteMeanThroughputMbps',mean(individual(:,2)),'pooledTimeThroughputMbps',bits/seconds/1e6, ...
   'totalTransmittedBits',attempted,'totalDeliveredBits',bits,'totalWallSeconds',seconds);
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
 end,end,end
end
T=struct2table(rows);writetable(T,fullfile(out,'aggregation_audit.csv'));
fprintf('RESOURCE_AGGREGATION_AUDIT_COMPLETE rows=%d\n',height(T));
