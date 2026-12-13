%RUN_PAPER_PARAMETER_STUDY Printed Eqs.(9)-(21); explicit missing-parameter study.
% No geometric-extension state or intent score is used. Selection uses only
% development scenarios; subsequent verification must use a new seed split.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
base=lbs_config();configs={};descriptions=struct([]);index=0;
for angleScale=[1 .1]
 for kinematicScale=[1 .1 .03 .01]
  for covariance={'propagated_dynamic','diagonal_fixed'}
   for carry={'per_model','fused'}
    for initialScale=[1 .1]
     c=base;c.paper.processStd(1:2)=base.paper.processStd(1:2)*angleScale;
     c.paper.processStd(3:6)=base.paper.processStd(3:6)*kinematicScale;
     c.paper.initialStd=base.paper.initialStd*initialScale;
     c.paper.stateCarry=carry{1};c.paper.interaction='none';
     if strcmp(covariance{1},'diagonal_fixed')
      c.paper.measurementCovariance='diagonal';c.paper.covarianceTime='frozen_initial';
     else,c.paper.measurementCovariance='propagated';c.paper.covarianceTime='observation';end
     index=index+1;configs{index}=c; %#ok<SAGROW>
     d=struct('id',index,'angleScale',angleScale,'kinematicScale',kinematicScale, ...
      'covariance',string(covariance{1}),'carry',string(carry{1}),'initialScale',initialScale);
     if isempty(descriptions),descriptions=d;else,descriptions(end+1)=d;end %#ok<SAGROW>
    end
   end
  end
 end
end
geometry=[10 11 55 32;16 15 85 48];firstSeed=51001;
screen=evaluate(configs,1:numel(configs),geometry,firstSeed,base);
screen=sortrows(screen,{'minimumRecall','balancedRecall','recognitionRate','positionRMSE'}, {'descend','descend','descend','ascend'});
top=screen.id(1:8).';refined=evaluate(configs,top,geometry,51002:51006,base);
refined=sortrows(refined,{'minimumRecall','balancedRecall','recognitionRate','positionRMSE'}, {'descend','descend','descend','ascend'});
selectedId=refined.id(1);selectedCfg=configs{selectedId};
outDir=fullfile(root,'results_original_reference','parameter_study');if ~exist(outDir,'dir'),mkdir(outDir);end
writetable(struct2table(descriptions),fullfile(outDir,'configurations.csv'));
writetable(screen,fullfile(outDir,'screening.csv'));writetable(refined,fullfile(outDir,'development_refinement.csv'));
metadata=reproduction_metadata(base);metadata.scope='Development-only tuning of unpublished Q/R/P0/recursion choices; printed motion equations unchanged';
metadata.probabilityModel='Original six-state equations and explicit sensitivity controls';
metadata.developmentSeeds=51001:51006;metadata.heldoutSeedsReserved=52001:52020;
save(fullfile(outDir,'selected_configuration.mat'),'base','configs','descriptions','screen','refined','selectedId','selectedCfg','geometry','metadata');
disp(refined);disp(descriptions(selectedId));fprintf('PAPER_PARAMETER_STUDY_COMPLETE: selected id=%d\n',selectedId);

function tableOut=evaluate(configs,ids,geometry,seeds,base)
data=cell(size(geometry,1),numel(seeds),3);
for g=1:size(geometry,1)
 s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3),'lateral',geometry(g,4), ...
  'height',-6.5,'preTime',2,'postTime',.75);
 for j=1:numel(seeds),for label=1:3
  s.label=label;data{g,j,label}=paper_maneuver_case(base,s,seeds(j));
 end,end
end
rows=struct([]);timer=tic;
for id=ids
 correct=zeros(3,1);total=zeros(3,1);recognized=0;errors=0;rmse=[];
 for g=1:size(geometry,1),for j=1:numel(seeds),for label=1:3
  total(label)=total(label)+1;
  try
   r=paper_track_case(data{g,j,label},configs{id});score=paper_score_case(data{g,j,label},r,16);
   correct(label)=correct(label)+(score.finalPrediction==label);
   recognized=recognized+isfinite(score.recognitionDelay);rmse(end+1)=score.positionRMSE; %#ok<AGROW>
  catch,errorFlag=lasterror; %#ok<LERR>
   errors=errors+1;fprintf('case error config=%d: %s\n',id,errorFlag.identifier);
  end
 end,end,end
 recall=correct./total;
 row=struct('id',id,'recallStraight',recall(1),'recallLeft',recall(2),'recallRight',recall(3), ...
  'minimumRecall',min(recall),'balancedRecall',mean(recall),'recognitionRate',recognized/sum(total), ...
  'positionRMSE',mean(rmse),'caseErrors',errors);
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
 if mod(id,8)==0,fprintf('parameter configs %d evaluated, %.1fs\n',numel(rows),toc(timer));end
end
tableOut=struct2table(rows);
end
