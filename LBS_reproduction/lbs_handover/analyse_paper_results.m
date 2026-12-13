%ANALYSE_PAPER_RESULTS Quantitative audit and standalone scientific figures.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'));
out=fullfile(root,'results_original_reference');V=load(fullfile(out,'validation_nseeds20','validation.mat'));
summary.validation=struct('passed',V.passed,'cases',height(V.T),'confusion',V.confusion,'recall',V.recall, ...
 'accuracy',mean(V.T.label==V.T.prediction),'preTurnFalseDecisionRate',mean(V.T.preTurnFalseDecision), ...
 'domainGuardCases',sum(V.T.domainGuards>0),'allFramesAcquired',all(V.T.frameAcquired), ...
 'CTT16ByTurnEndRate',mean(V.T.byTurnEnd),'meanPositionRMSE',mean(V.T.positionRMSE));
summary.validation.activeAccuracyByClass=zeros(3,1);summary.validation.medianDelayByClass=zeros(3,1);
for m=1:3
 selected=V.T.label==m;summary.validation.activeAccuracyByClass(m)=mean(V.T.activeAccuracy(selected));
 summary.validation.medianDelayByClass(m)=median(V.T.recognitionDelay(selected),'omitnan');
end
fig=figure('Visible','off','Position',[80 80 1100 720]);tiledlayout(3,1,'TileSpacing','compact');labels={'Straight','Left','Right'};
for m=1:3
 nexttile;d=V.examples{m}.data;r=V.examples{m}.result;plot(d.t(:),reshape(r.p,3,[]).','LineWidth',1.1);
 xline(d.scenario.preTime,'k--','Maneuver onset');ylim([0 1]);ylabel('Model probability');title(labels{m});grid on;
 if m==1,legend(labels,'Location','southwest','Orientation','horizontal','FontSize',8);end
end
xlabel('Time (s)');exportgraphics(fig,fullfile(out,'heldout_probability_examples.png'),'Resolution',160);close(fig);
targets=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');
pairRows=table();
for dataset={'osm','synthetic'}
 name=dataset{1};folder=fullfile(out,'routes',[name '_nmc20']);S=load(fullfile(folder,'all_results.mat'));
 k=find(S.Ks==16);cells=S.records(4,k,:,:);original=[cells{:}];cells=S.records(3,k,:,:);distance=[cells{:}];
 summary.(name)=struct('Ks',S.Ks,'M',S.M,'algorithmLabels',{S.algs},'route6Handovers',S.trace.nHO, ...
  'route6HandoverEvents',S.trace.events,'domainGuardObservations',sum([original.domainGuardObservations]), ...
  'beamPredictionGuards',sum([original.beamPredictionGuards]), ...
  'originalObservationFraction',sum([original.originalActiveObservations])/sum([original.observations]), ...
  'originalBERK16',S.M.ber(4,k),'distanceBERK16',S.M.ber(3,k), ...
  'originalThroughputK16',S.M.thr(4,k),'distanceThroughputK16',S.M.thr(3,k));
 for metric={'meanBER','thr','intPct'}
  field=metric{1};A=reshape([original.(field)],6,[]);B=reshape([distance.(field)],6,[]);D=A-B;
  stream=RandStream('mt19937ar','Seed',64000);boot=zeros(2000,1);
  for b=1:numel(boot)
   routeMean=zeros(6,1);for route=1:6,routeMean(route)=mean(D(route,randi(stream,size(D,2),1,size(D,2))));end
   boot(b)=mean(routeMean);
  end
  boot=sort(boot);pairRows=[pairRows;table(string(name),string(field),mean(A,'all'),mean(B,'all'),mean(D,'all'),boot(50),boot(1950), ...
   'VariableNames',{'dataset','metric','originalMean','distanceMean','difference','ciLow','ciHigh'})]; %#ok<AGROW>
 end
 fig=figure('Visible','off','Position',[70 70 1250 820]);tiledlayout(2,3,'TileSpacing','loose','Padding','loose');
 map={'BER','ber',1;'handoverRate','rate',1;'interruptionPercent','intPct',1;'throughputMbps','thr',1;'outageBER1e2Percent','berOut2',100;'outageLoSPercent','losOut',100};
 titles={'BER (zeros shown at 1e-8)','Handover rate (1/s)','Interruption (%)','Throughput (Mbps)','Outage BER > 0.01 (%)','Outage without LoS (%)'};
 for p=1:6
  nexttile;paperProb=targets.value(targets.metric==map{p,1}&targets.algorithm=="PROB");paperDist=targets.value(targets.metric==map{p,1}&targets.algorithm=="DIST");
  oursProb=S.M.(map{p,2})(4,:)*map{p,3};oursDist=S.M.(map{p,2})(3,:)*map{p,3};
  if p==1
   semilogy(S.Ks,max(oursProb,1e-8),'-o',S.Ks,max(oursDist,1e-8),'-s',S.Ks,paperProb,'--o',S.Ks,paperDist,'--s','LineWidth',1.1);
  else,plot(S.Ks,oursProb,'-o',S.Ks,oursDist,'-s',S.Ks,paperProb,'--o',S.Ks,paperDist,'--s','LineWidth',1.1);end
  title(titles{p},'FontSize',10);xlabel('CTT');grid on;xticks(S.Ks);set(gca,'FontSize',9);
  if p==1,legend({'Local PROB','Local DIST','Paper PROB','Paper DIST'},'Location','northeast','FontSize',8);end
 end
 sgtitle([upper(name) ': reconstructed settings versus published targets']);
 exportgraphics(fig,fullfile(folder,'paper_comparison.png'),'Resolution',160);exportgraphics(fig,fullfile(folder,'paper_comparison.pdf'));close(fig);
 r=S.trace;fig=figure('Visible','off','Position',[70 70 1150 440]);
 p=r.rec.p;times=r.rec.measurementT;colors=lines(3);
 for m=1:3
  solid=p(m,:);solid(~r.rec.upd)=NaN;frozen=p(m,:);frozen(r.rec.upd)=NaN;
  plot(times,solid,'LineWidth',1.1,'Color',colors(m,:));hold on;plot(times,frozen,'--','Color',colors(m,:),'HandleVisibility','off');
 end
 for t=r.rec.hoT,xline(t,'k:','HandleVisibility','off');end
 ylim([0 1]);xlabel('Time (s)');ylabel('Raw IMM probability');grid on;legend(labels,'Location','southwest','Orientation','horizontal','FontSize',8);
 title([upper(name) ' Route 6: printed equations and causal local axes; CTT=16']);
 exportgraphics(fig,fullfile(folder,'route6_probability.png'),'Resolution',160);close(fig);
end
writetable(pairRows,fullfile(out,'routes','paired_k16_summary.csv'));
summary.pairedK16=table2struct(pairRows);summary.scope='Reconstruction under explicit missing-parameter/local-axis assumptions; not exact recovery of author scene';
fid=fopen(fullfile(out,'summary.json'),'w');fprintf(fid,'%s\n',jsonencode(summary,PrettyPrint=true));fclose(fid);
disp(pairRows);fprintf('ORIGINAL_RESULTS_ANALYSIS_COMPLETE\n');
