%RUN_SIX_VALIDATION Frozen independent validation before full-route execution.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
stage=getenv('LBS_SIX_STAGE');if isempty(stage),stage='validation';end
assert(ismember(stage,{'development','validation'}));cfg=lbs_config();
runUnitChecks(root);unitPassed=true;
if strcmp(stage,'development')
 geometry=[8 8 45 28;12 12 60 35;20 18 90 50];seeds=20001:20003;rotations=(0:3)*pi/2;
else
 geometry=[7 9 40 25;13 15 70 42;19 20 100 55];seeds=30001:30010;rotations=(0:7)*pi/4;
end
noiseScales=[1 2];sides=[1 -1];rows=struct([]);examples=cell(3,1);bench=tic;
for noise=noiseScales
 for side=sides
  for g=1:size(geometry,1)
   s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3), ...
    'lateral',side*geometry(g,4),'height',-6.5,'preTime',2.5,'postTime',.75, ...
    'translation',[123;-57],'noiseScale',noise);
   for rotation=rotations
    s.rotation=rotation;
    for seed=seeds
     for label=1:3
      s.label=label;data=global_maneuver_case(cfg,s,seed);result=six_track_case(data,cfg);
      score=paper_score_case(data,result,16);falseTurn=preFalseTurn(data,result,16);
      turnDuration=pi*s.radius/(2*s.speed);
      row=struct('noiseScale',noise,'side',side,'geometry',g,'rotation',rotation, ...
       'seed',seed,'label',label,'prediction',score.finalPrediction, ...
       'pStraight',score.finalProbabilities(1),'pLeft',score.finalProbabilities(2), ...
       'pRight',score.finalProbabilities(3),'recognitionDelay',score.recognitionDelay, ...
       'byTurnEnd',isfinite(score.recognitionDelay)&&score.recognitionDelay<=turnDuration, ...
       'falseTurnBefore',falseTurn,'positionRMSE',score.positionRMSE);
      if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
      if noise==1 && side==1 && g==1 && rotation==0 && seed==seeds(1)
       examples{label}=struct('data',data,'result',result);
      end
     end
    end
   end
  end
  fprintf('%s noise=%g side=%+d completed (%d cases, %.1fs)\n',stage,noise,side,numel(rows),toc(bench));
 end
end
trials=struct2table(rows);summary=table();passed=true;
for noise=noiseScales
 for side=sides
  group=trials(trials.noiseScale==noise & trials.side==side,:);
  recall=zeros(3,1);for label=1:3,q=group(group.label==label,:);recall(label)=mean(q.prediction==label);end
  turning=group(group.label>1,:);byEnd=mean(turning.byTurnEnd);
  straight=group(group.label==1,:);falseRate=mean(straight.falseTurnBefore);
  gate=all(recall>=.95) && byEnd>=.90 && falseRate<=.05;passed=passed&&gate;
  summary=[summary;table(noise,side,height(group),recall(1),recall(2),recall(3),byEnd,falseRate,gate, ...
   'VariableNames',{'noiseScale','side','cases','recallStraight','recallLeft','recallRight', ...
   'turnRecognitionByEnd','falseTurnBefore','passed'})]; %#ok<AGROW>
 end
end
outDir=fullfile(root,'results_six_validation',stage);if ~exist(outDir,'dir'),mkdir(outDir);end
writetable(trials,fullfile(outDir,'trial_metrics.csv'));writetable(summary,fullfile(outDir,'validation_summary.csv'));
disp(summary);revision=six_revision(root);nSeeds=numel(seeds);protocolVersion=1;
metadata=reproduction_metadata(cfg);metadata.model='Six-state geometric extension, separate causal intent';
metadata.probabilityModel='Geometric six-component tracking; separate intent confidence and curvature posterior';
metadata.pairedRotations=true;metadata.thresholds=struct('minimumRecall',.95,'minimumByTurnEnd',.90,'maximumFalseTurn',.05);
save(fullfile(outDir,'validation.mat'),'cfg','geometry','seeds','rotations','noiseScales','sides', ...
 'trials','summary','passed','revision','nSeeds','protocolVersion','stage','metadata','examples','unitPassed');
plotValidation(examples,trials,outDir,stage);
fprintf('SIX_%s_COMPLETE: passed=%d, %d cases\n',upper(stage),passed,height(trials));

function yes=preFalseTurn(data,r,K)
[~,m]=max(reshape(r.p,3,[]),[],1);ready=r.eligible(:).';time=data.t(:).';count=0;last=0;yes=false;
for q=find(time<data.scenario.preTime)
 if ~ready(q)||m(q)==1,count=0;last=0;continue;end
 if m(q)==last,count=count+1;else,last=m(q);count=1;end
 if count>=K,yes=true;return;end
end
end

function runUnitChecks(root)
run(fullfile(root,'tests','test_core.m'));
run(fullfile(root,'tests','test_paper_block.m'));
run(fullfile(root,'tests','test_six_global.m'));
end

function plotValidation(examples,trials,outDir,stage)
names={'Straight','Left','Right'};
f=figure('Visible','off','Color','w','Position',[50 50 1250 410]);
layout=tiledlayout(f,1,3,'TileSpacing','compact','Padding','compact');
for label=1:3
 e=examples{label};ax=nexttile(layout);h=plot(ax,e.data.t(:),reshape(e.result.p,3,[])','LineWidth',1.3);
 hold(ax,'on');grid(ax,'on');xline(ax,e.data.scenario.preTime,':k');ylim(ax,[0 1]);
 xlabel(ax,'Time (s)');ylabel(ax,'Intent confidence');title(ax,names{label});
 if label==1,legendAxes=ax;legendHandles=h;end
end
legendItem=legend(legendAxes,legendHandles,names,'Orientation','horizontal');legendItem.Layout.Tile='south';
title(layout,['Six-state geometric extension: ',stage,' first fixed case']);
exportgraphics(f,fullfile(outDir,'intent_probabilities.png'),'Resolution',160);close(f);
f=figure('Visible','off','Color','w','Position',[50 50 950 760]);
layout=tiledlayout(f,2,2,'TileSpacing','compact','Padding','compact');
for n=1:2
 for s=1:2
  side=1;if s==2,side=-1;end
  group=trials(trials.noiseScale==n & trials.side==side,:);C=zeros(3);
  for k=1:height(group),C(group.label(k),group.prediction(k))=C(group.label(k),group.prediction(k))+1;end
  A=100*C./sum(C,2);ax=nexttile(layout);imagesc(ax,A,[0 100]);axis(ax,'square');
  xticks(ax,1:3);yticks(ax,1:3);xticklabels(ax,names);yticklabels(ax,names);xlabel(ax,'Predicted');ylabel(ax,'True');
  title(ax,sprintf('Noise x%d, side %+d',n,side));
  for i=1:3,for j=1:3
   color='w';if A(i,j)>=45,color='k';end
   text(ax,j,i,sprintf('%.1f%%',A(i,j)),'HorizontalAlignment','center','Color',color);
  end,end
 end
end
title(layout,'Paired rotations included; counts are transformation cases');
exportgraphics(f,fullfile(outDir,'confusion_matrices.png'),'Resolution',160);close(f);
end
