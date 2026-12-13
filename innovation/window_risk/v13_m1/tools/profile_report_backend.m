function profile_report_backend(runId)
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup();innovation_warmup(e);out=fullfile(root,'experiments','pilot',runId);
folders=dir(fullfile(out,'*_r*'));allTime=[];rows=struct([]);
for k=1:numel(folders)
 files=dir(fullfile(folders(k).folder,folders(k).name,'trace_*_VALUE.mat'));
 for j=1:numel(files)
  if isempty(regexp(files(j).name,'_seed\d+_VALUE\.mat$','once')),continue;end
  q=load(fullfile(files(j).folder,files(j).name),'r');r=q.r;z=r.probeDecisions;
  if isempty(z),continue;end
  allTime=[allTime [z.guardSeconds]]; %#ok<AGROW>
  selected=find(arrayfun(@(a)~isempty(a.reportCache),r.plans),1);if isempty(selected),continue;end
  cache=r.plans(selected).reportCache;serving=z(1).servingSNR;neighbour=z(1).neighbourSNR;
  seconds=zeros(20,1);
  for n=1:20,timer=tic;[a,b]=innovation_report_choice(cache,serving,neighbour,e.cfg);seconds(n)=toc(timer);end %#ok<ASGLU>
  row=struct('file',string(files(j).name),'actions',size(cache.values,2),'hasFallback',isfield(cache,'fallback'), ...
   'firstReplaySeconds',seconds(1),'warmReplayMaximum',max(seconds(4:end)),'warmReplayMedian',median(seconds(4:end)));
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
 end
end
writetable(struct2table(rows),fullfile(out,'report_backend_replay.csv'));
fprintf('REPORT_REALTIME_PERCENTILES_US %s\n',mat2str(prctile(allTime*1e6,[0 50 75 90 95 99 100]),8));
fprintf('REPORT_REPLAY_MAX_COLD_US %.3f WARM_US %.3f\n',max([rows.firstReplaySeconds])*1e6,max([rows.warmReplayMaximum])*1e6);
end
