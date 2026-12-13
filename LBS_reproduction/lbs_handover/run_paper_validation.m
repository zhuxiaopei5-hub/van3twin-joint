%RUN_PAPER_VALIDATION Frozen original-equation recognition across local frames.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
cfg=paper_repro_config();revision=paper_revision(root);nSeeds=20;
if ~isempty(getenv('LBS_PAPER_SEEDS')),nSeeds=str2double(getenv('LBS_PAPER_SEEDS'));end
assert(isfinite(nSeeds) && nSeeds>=1 && nSeeds==fix(nSeeds));
geometry=[7.5 11 50 30;13 14 75 43;19.5 19 110 65];
rotations=[0 .7 1.9 -2.1];rows=struct([]);examples=cell(3,1);timer=tic;
out=fullfile(root,'results_original_reference',sprintf('validation_nseeds%d',nSeeds));if ~exist(out,'dir'),mkdir(out);end
checkpoint=fullfile(out,'progress.mat');completed=false(2,2,3);
if exist(checkpoint,'file')
 C=load(checkpoint);assert(isequal(C.revision,revision) && isequal(C.cfg,cfg) && C.nSeeds==nSeeds,'Validation checkpoint stale');
 rows=C.rows;examples=C.examples;completed=C.completed;
end
% Declared before final data are generated, rather than fitted to outcomes.
gates=struct('minimumClassRecall',.95,'maximumPreTurnDecisionRate',.05,'maximumDomainGuardCases',0);
noiseLevels=[1 2];sides=[1 -1];
for ni=1:2
 noise=noiseLevels(ni);
 for si=1:2
  side=sides(si);
  for g=1:size(geometry,1)
   if completed(ni,si,g),continue;end
   s=struct('speed',geometry(g,1),'radius',geometry(g,2),'distance',geometry(g,3), ...
    'lateral',side*geometry(g,4),'height',-6.5,'preTime',2.5,'postTime',.75, ...
    'translation',[123;-57],'noiseScale',noise);
   for angle=rotations
    s.rotation=angle;
    for j=1:nSeeds
     seed=53000+100*g+j;
     for label=1:3
      s.label=label;d=global_maneuver_case(cfg,s,seed);r=paper_local_track_case(d,cfg);
      scored=r;scored.x(3:4,:,:)=r.position;score=paper_score_case(d,scored,16);
      falseDecision=false;last=0;count=0;
      [~,pred]=max(reshape(r.p,3,[]),[],1);times=d.t(:).';
      for k=find(times<s.preTime)
       if ~r.update(k) || pred(k)==1,last=0;count=0;continue;end
       if pred(k)==last,count=count+1;else,last=pred(k);count=1;end
       if count>=16,falseDecision=true;end
      end
      row=struct('noiseScale',noise,'side',side,'geometry',g,'rotation',angle,'seed',seed,'label',label, ...
       'prediction',score.finalPrediction,'activeAccuracy',score.activeAccuracy, ...
       'recognitionDelay',score.recognitionDelay,'byTurnEnd',isfinite(score.recognitionDelay) && ...
        score.recognitionDelay<=pi*s.radius/(2*s.speed),'preTurnFalseDecision',falseDecision, ...
       'positionRMSE',score.positionRMSE,'domainGuards',r.guardCount,'frameAcquired',r.frame.ready);
      if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
      if noise==1 && side==1 && g==1 && angle==0 && j==1,examples{label}=struct('data',d,'result',r);end
     end
    end
   end
   completed(ni,si,g)=true;save(checkpoint,'rows','examples','completed','revision','cfg','nSeeds');
   fprintf('Original final validation noise=%d side=%d geometry=%d, %d cases, %.1fs\n',noise,side,g,numel(rows),toc(timer));
  end
 end
end
T=struct2table(rows);confusion=zeros(3);for k=1:height(T),confusion(T.label(k),T.prediction(k))=confusion(T.label(k),T.prediction(k))+1;end
recall=diag(confusion)./sum(confusion,2);
recognitionPassed=all(recall>=gates.minimumClassRecall) && mean(T.preTurnFalseDecision)<=gates.maximumPreTurnDecisionRate ...
 && sum(T.domainGuards>0)<=gates.maximumDomainGuardCases && all(T.frameAcquired);
unitPassed=runChecks(root);passed=recognitionPassed && unitPassed;
metadata=reproduction_metadata(cfg);metadata.probabilityModel='Raw original six-state IMM posterior with causal local axes; no geometric intent score';
metadata.implementationRevision=revision;metadata.geometry=geometry;metadata.testSeedsFormula='53000+100*geometry+index';
metadata.developmentSeeds=[51001:51006 51201:51206];metadata.failedEarlierTestSeeds=52001:52020;
metadata.scope='Paired transformations and noise scales; rotations, classes and scales share noise draws, not independent trials';
writetable(T,fullfile(out,'cases.csv'));save(fullfile(out,'validation.mat'),'cfg','revision','T','confusion','recall','gates', ...
 'recognitionPassed','unitPassed','passed','nSeeds','metadata','examples');
disp(confusion);disp(recall);fprintf('ORIGINAL_FINAL_VALIDATION: passed=%d, %d paired cases, accuracy=%.5f, pre-turn CTT16 false decision=%.5f\n', ...
 passed,height(T),mean(T.label==T.prediction),mean(T.preTurnFalseDecision));

function ok=runChecks(root)
run(fullfile(root,'tests','test_core.m'));run(fullfile(root,'tests','test_paper_block.m'));
run(fullfile(root,'tests','test_six_global.m'));run(fullfile(root,'tests','test_paper_reconstruction.m'));ok=true;
end
