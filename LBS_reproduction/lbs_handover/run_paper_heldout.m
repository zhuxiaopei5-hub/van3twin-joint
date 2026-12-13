%RUN_PAPER_HELDOUT Independent canonical-domain test of printed equations.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
% Preserve the first failed holdout even after the final wrapper changes.
initial=load(fullfile(root,'results_original_reference','parameter_study','selected_configuration.mat'),'selectedCfg');
cfg=initial.selectedCfg;geometry=[8 10 45 25;12 13 70 40;18 17 100 60];
rows=struct([]);timer=tic;
for g=1:size(geometry,1)
 s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3), ...
  'lateral',geometry(g,4),'height',-6.5,'preTime',2,'postTime',.75);
 for seed=52001:52020
  for label=1:3
   s.label=label;d=paper_maneuver_case(cfg,s,seed);r=paper_track_case(d,cfg);a=paper_score_case(d,r,16);
   p=reshape(r.p,3,[]);[~,m]=max(p,[],1);pre=d.t(:).'<s.preTime;
   row=struct('geometry',g,'seed',seed,'label',label,'prediction',a.finalPrediction, ...
    'activeAccuracy',a.activeAccuracy,'activeCoverage',a.activeCoverage,'positionRMSE',a.positionRMSE, ...
    'recognitionDelay',a.recognitionDelay,'firstDecision',a.firstDecision, ...
    'preTurnFalseFraction',mean(m(pre)~=1));
   if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
  end
 end
 fprintf('original canonical held-out geometry %d/3, %.1fs\n',g,toc(timer));
end
T=struct2table(rows);confusion=zeros(3);for k=1:height(T),confusion(T.label(k),T.prediction(k))=confusion(T.label(k),T.prediction(k))+1;end
recall=diag(confusion)./sum(confusion,2);recognitionRate=mean(isfinite(T.recognitionDelay));
metadata=reproduction_metadata(cfg);metadata.scope='Printed Eq.(9)-(21), new canonical geometries and held-out seeds; no geometric intent extension';
metadata.probabilityModel='Original six-state equations, initial development configuration 14; retained failed holdout';
metadata.heldoutSeeds=52001:52020;metadata.developmentSeeds=51001:51006;
out=fullfile(root,'results_original_reference','heldout_canonical');if ~exist(out,'dir'),mkdir(out);end
writetable(T,fullfile(out,'cases.csv'));save(fullfile(out,'validation.mat'),'cfg','geometry','T','confusion','recall','recognitionRate','metadata');
disp(confusion);disp(recall);fprintf('ORIGINAL_HELDOUT_COMPLETE: %d cases, accuracy %.4f, CTT16 recognition %.4f\n',height(T),mean(T.label==T.prediction),recognitionRate);
