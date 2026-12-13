function audit_decisions(runId)
root=fileparts(fileparts(mfilename('fullpath')));out=fullfile(root,'experiments/pilot',runId);
folders=dir(fullfile(out,'*_r*'));rows=struct([]);
for f=1:numel(folders)
 d=fullfile(folders(f).folder,folders(f).name);a=load(fullfile(d,'checkpoint.mat'),'c');
 for method={'VALUE','NO_RECOVERY'}
 files=dir(fullfile(d,['trace_*_' method{1} '.mat']));
 keep=cellfun(@(name)~isempty(regexp(name,['_seed\d+_' method{1} '\.mat$'],'once')),{files.name});files=files(keep);
 for j=1:numel(files)
  q=load(fullfile(files(j).folder,files(j).name),'r');r=q.r;assert(strcmp(r.method,method{1}));z=r.probeDecisions;
  guard=0;miss=0;fallback=0;evidence=0;
  if ~isempty(z)
   guard=max([z.guardSeconds]);miss=sum([z.guardSeconds]>a.c.innovation.reportDecisionDelay);
   fallback=sum([z.posteriorFallback]);evidence=sum([z.evidenceHold] & ~[z.deadlineMiss]);
  end
  row=struct('dataset',string(folders(f).name),'method',string(method{1}),'trace',string(files(j).name), ...
   'reportDecisions',numel(z),'reportDeadlineMisses',miss,'maximumReportCPUSeconds',guard, ...
   'reportDecisionDelaySeconds',a.c.innovation.reportDecisionDelay,'unsupportedReports',fallback, ...
   'evidenceHolds',evidence,'revokedRetentions',numel(r.recoveries),'cancelledScheduledProbes',r.scheduledProbeCancellations);
  row.modelCertifiedCommands=0;if ~isempty(r.eventLog),row.modelCertifiedCommands=sum(strcmp({r.eventLog.origin},'quality-model-DIST'));end
  row.confirmedRecoveryCommands=0;if ~isempty(r.eventLog),row.confirmedRecoveryCommands=sum(strcmp({r.eventLog.origin},'quality-confirmed-recovery'));end
  row.recoveryQueryPlans=0;if ~isempty(r.plans),row.recoveryQueryPlans=sum([r.plans.recoveryQuery]);end
  row.replans=numel(r.reportPlans);row.dispatchChecks=r.dispatchCalls;row.dispatchMisses=r.dispatchMisses;row.dispatchMaximum=r.dispatchMaximumSeconds;
  row.badTargetRejectionLogs=0;row.backwardRejectionLogs=0;row.reacquisitionLogs=0;
  if ~isempty(r.dispatchLog)
   row.badTargetRejectionLogs=sum(strcmp({r.dispatchLog.reason},'confirmed-poor-target'));
   row.backwardRejectionLogs=sum(strcmp({r.dispatchLog.reason},'behind-confident-motion'));
   row.reacquisitionLogs=sum(strcmp({r.dispatchLog.reason},'motion-reacquisition'));
  end
  if ~isempty(r.reportPlans),assert(all([r.reportPlans.maxMessageDelivery]<=[r.reportPlans.time]+1e-10));end
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
 end
 end
end
assert(numel(rows)==144);
writetable(struct2table(rows),fullfile(out,'decision_audit.csv'));
v=rows([rows.method]=="VALUE");
fprintf('DECISION_AUDIT allTraces%d VALUEdecisions%d VALUEdeadlineMisses%d VALUEevidenceHolds%d\n', ...
 numel(rows),sum([v.reportDecisions]),sum([v.reportDeadlineMisses]),sum([v.evidenceHolds]));
end
