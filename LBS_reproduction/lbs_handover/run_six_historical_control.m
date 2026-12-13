%RUN_SIX_HISTORICAL_CONTROL Paired regression on the prior 360 cases.
% These noise seeds are historical controls, not the new final holdout.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
cfg=lbs_config();old=readtable(fullfile(root,'results_paper_alignment','trial_metrics.csv'),'TextType','string');
geometry=[8 10 45 32;14 11 70 40;20 16 95 48];rows=struct([]);
for side=[1 -1]
 variant="printed_block";if side<0,variant="negative_y_layout_control";end
 for g=1:3
  s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3), ...
   'lateral',side*geometry(g,4),'height',-6.5,'preTime',2,'postTime',.75, ...
   'rotation',0,'translation',[0;0],'noiseScale',1);
  for seed=10001:10020
   for label=1:3
    s.label=label;d=global_maneuver_case(cfg,s,seed);r=six_track_case(d,cfg);
    [~,prediction]=max(r.blockP(:,end));base=old(old.variant==variant & old.geometry==g & old.seed==seed & old.label==label,:);
    assert(height(base)==1);
    row=struct('side',side,'geometry',g,'seed',seed,'label',label,'printedPrediction',base.prediction,'geometricPrediction',prediction);
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
   end
  end
 end
end
trials=struct2table(rows);summary=table();
for side=[1 -1]
 for label=1:3
  q=trials(trials.side==side & trials.label==label,:);
  summary=[summary;table(side,label,height(q),sum(q.printedPrediction==label),sum(q.geometricPrediction==label), ...
   'VariableNames',{'side','label','trials','printedCorrect','geometricCorrect'})]; %#ok<AGROW>
 end
end
outDir=fullfile(root,'results_six_validation','historical_control');if ~exist(outDir,'dir'),mkdir(outDir);end
writetable(trials,fullfile(outDir,'paired_predictions.csv'));writetable(summary,fullfile(outDir,'paired_summary.csv'));
metadata=reproduction_metadata(cfg);save(fullfile(outDir,'historical_control.mat'),'trials','summary','metadata');disp(summary);
fprintf('HISTORICAL_SIX_CONTROL_COMPLETE: %d paired cases\n',height(trials));
