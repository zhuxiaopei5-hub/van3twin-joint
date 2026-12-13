%RUN_PAPER_ROBUSTNESS_STUDY New development study after failed first holdout.
% The first holdout is retained as a failed audit; it is not a final test.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
S=load(fullfile(root,'results_original_reference','parameter_study','selected_configuration.mat'));
base=lbs_config();ids=find([S.descriptions.carry]=="per_model" & [S.descriptions.initialScale]==.1);
assert(numel(ids)==16,'Expected the sixteen per-model candidates with reduced initial variance');
configs=S.configs(ids);names=string(compose('grid_%d',ids));
for angleScale=[3 10]
 for diagonal=[false true]
  c=paper_repro_config();c.paper.processStd(1:2)=base.paper.processStd(1:2)*angleScale;
  if diagonal,c.paper.measurementCovariance='diagonal';c.paper.covarianceTime='frozen_initial';
  else,c.paper.measurementCovariance='propagated';c.paper.covarianceTime='observation';end
  configs{end+1}=c;names(end+1)=sprintf('angle_%d_diagonal_%d',angleScale,diagonal); %#ok<SAGROW>
 end
end
geometry=[10 11 55 32;16 15 85 48;8 10 45 25;12 13 70 40;18 17 100 60];rows=struct([]);timer=tic;
data={};
for g=1:size(geometry,1)
 s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3), ...
  'lateral',geometry(g,4),'height',-6.5,'preTime',2,'postTime',.75);
 for seed=51201:51206,for noise=[1 2],for label=1:3
  c=base;c.meas.sigTheta=c.meas.sigTheta*noise;c.meas.sigPhi=c.meas.sigPhi*noise;
  c.meas.sigD=c.meas.sigD*noise;c.meas.sigV=c.meas.sigV*noise;
  s.label=label;data{end+1}=paper_maneuver_case(c,s,seed); %#ok<SAGROW>
 end,end,end
end
for j=1:numel(configs)
 correct=zeros(3,1);total=zeros(3,1);accuracy=zeros(3,1);preFalse=0;errors=0;
 for k=1:numel(data)
  d=data{k};label=d.scenario.label;total(label)=total(label)+1;
  try
   r=paper_track_case(d,configs{j});a=paper_score_case(d,r,16);
   correct(label)=correct(label)+(a.finalPrediction==label);accuracy(label)=accuracy(label)+a.activeAccuracy;
   [~,m]=max(reshape(r.p,3,[]),[],1);pre=d.t(:).'<d.scenario.preTime;preFalse=preFalse+mean(m(pre)~=1);
  catch e,errors=errors+1;fprintf('config %d error %s\n',j,e.identifier);end
 end
 recall=correct./total;accuracy=accuracy./total;
 row=struct('index',j,'name',names(j),'recallStraight',recall(1),'recallLeft',recall(2),'recallRight',recall(3), ...
  'minimumRecall',min(recall),'balancedRecall',mean(recall),'activeStraight',accuracy(1), ...
  'activeLeft',accuracy(2),'activeRight',accuracy(3),'balancedActiveAccuracy',mean(accuracy), ...
  'preTurnFalseFraction',preFalse/numel(data),'caseErrors',errors);
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
 fprintf('robustness development %d/%d, %.1fs\n',j,numel(configs),toc(timer));
end
T=struct2table(rows);T=sortrows(T,{'minimumRecall','balancedRecall','balancedActiveAccuracy','preTurnFalseFraction'}, ...
 {'descend','descend','descend','ascend'});selectedIndex=T.index(1);selectedCfg=configs{selectedIndex};
out=fullfile(root,'results_original_reference','robustness_study');if ~exist(out,'dir'),mkdir(out);end
writetable(T,fullfile(out,'development.csv'));metadata.developmentSeeds=51201:51206;metadata.finalTestSeeds=53001:53020;
metadata.scope='Parameter selection on broadened development cases only; first test kept as failed validation';
save(fullfile(out,'selected_configuration.mat'),'configs','names','T','geometry','selectedIndex','selectedCfg','metadata');disp(T);
fprintf('PAPER_ROBUSTNESS_STUDY_COMPLETE: selected %s\n',names(selectedIndex));
