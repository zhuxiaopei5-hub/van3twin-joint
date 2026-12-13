%RUN_PAPER_COUNTER_SELECTION Check pre-maneuver false triggers on development.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
S=load(fullfile(root,'results_original_reference','robustness_study','selected_configuration.mat'));
T=S.T;T.preTurnCTT16FalseRate=nan(height(T),1);base=lbs_config();data={};
for g=1:size(S.geometry,1)
 v=S.geometry(g,:);s=struct('speed',v(1),'radius',v(2),'distance',v(3),'lateral',v(4), ...
  'height',-6.5,'preTime',2,'postTime',.75,'label',1);
 for seed=51201:51206,for noise=[1 2]
  c=base;c.meas.sigTheta=c.meas.sigTheta*noise;c.meas.sigPhi=c.meas.sigPhi*noise;
  c.meas.sigD=c.meas.sigD*noise;c.meas.sigV=c.meas.sigV*noise;
  d=paper_maneuver_case(c,s,seed);keep=d.t(1,:)<s.preTime;d.Z=d.Z(:,:,keep);d.t=d.t(:,keep);data{end+1}=d; %#ok<SAGROW>
 end,end
end
for row=find(T.minimumRecall==1).'
 falseCases=0;
 for j=1:numel(data)
  d=data{j};r=paper_track_case(d,S.configs{T.index(row)});[~,m]=max(reshape(r.p,3,[]),[],1);
  count=0;last=0;falseDecision=false;
  for k=1:numel(m)
   if ~r.update(k) || m(k)==1,count=0;last=0;continue;end
   if m(k)==last,count=count+1;else,last=m(k);count=1;end
   if count>=16,falseDecision=true;end
  end
  falseCases=falseCases+falseDecision;
 end
 T.preTurnCTT16FalseRate(row)=falseCases/numel(data);
 fprintf('Development pre-turn counter %s false rate %.4f\n',T.name(row),T.preTurnCTT16FalseRate(row));
end
eligible=T.minimumRecall==1 & T.preTurnCTT16FalseRate<=.05;
assert(any(eligible),'No development candidate passed recall and false-trigger criteria');
ranked=sortrows(T(eligible,:),{'preTurnCTT16FalseRate','balancedActiveAccuracy','preTurnFalseFraction'}, {'ascend','descend','ascend'});
selectedIndex=ranked.index(1);selectedCfg=S.configs{selectedIndex};
out=fullfile(root,'results_original_reference','robustness_study');writetable(T,fullfile(out,'counter_selection.csv'));
metadata=S.metadata;metadata.selection='Perfect development final-class recall; <=5% pre-turn CTT16 false cases; then false cases, active accuracy, raw pre-turn fraction';
save(fullfile(out,'final_development_configuration.mat'),'T','ranked','selectedIndex','selectedCfg','metadata');
disp(ranked);fprintf('PAPER_COUNTER_SELECTION_COMPLETE: %s\n',ranked.name(1));disp(selectedCfg.paper);
