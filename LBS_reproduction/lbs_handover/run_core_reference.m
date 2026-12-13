%RUN_CORE_REFERENCE Held-out physical maneuver recognition and equation audit.
% All covariance/process settings are fixed before the held-out seeds run.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L2_tracking'));
cfg=lbs_config();nSeeds=20;
if ~isempty(getenv('LBS_CORE_SEEDS'))
    nSeeds=str2double(getenv('LBS_CORE_SEEDS'));
    assert(isfinite(nSeeds)&&nSeeds>=1&&nSeeds==fix(nSeeds),'Invalid LBS_CORE_SEEDS');
end
seeds=10001:(10000+nSeeds);outDir=fullfile(root,'results_paper_alignment');
if ~exist(outDir,'dir'),mkdir(outDir);end
variants={'printed_block','sequential_elapsed_control','diagonal_covariance_control', ...
    'minus_sign_diagnostic','negative_y_layout_control'};
geometry=[8 10 45 32;14 11 70 40;20 16 95 48]; % [speed,radius,initial |x|,y]
rows=struct([]);examples=cell(3,1);confusion=zeros(3,3,numel(variants));variantConfigs=cell(size(variants));
clock=tic;
for v=1:numel(variants)
    c=cfg;
    if v==2,c.paper.updateMode='sequential_elapsed';end
    if v==3,c.paper.measurementCovariance='diagonal';end
    if v==4,c.paper.angleVariant='minus_sign_diagnostic';end
    variantConfigs{v}=c;
    for g=1:size(geometry,1)
        scenario.speed=geometry(g,1);scenario.radius=geometry(g,2);
        scenario.distance=geometry(g,3);scenario.lateral=geometry(g,4);
        scenario.preTime=2;scenario.postTime=.75;scenario.height=-6.5;
        if v==5,scenario.lateral=-scenario.lateral;end
        for seed=seeds
            for label=1:3
                scenario.label=label;
                data=paper_maneuver_case(c,scenario,seed);result=paper_track_case(data,c);
                score=paper_score_case(data,result,16);
                row=struct();row.variant=string(variants{v});row.geometry=g;row.seed=seed;row.label=label;
                row.prediction=score.finalPrediction;
                row.pStraight=score.finalProbabilities(1);row.pLeft=score.finalProbabilities(2);row.pRight=score.finalProbabilities(3);
                row.activeAccuracy=score.activeAccuracy;row.activeCoverage=score.activeCoverage;
                row.positionRMSE=score.positionRMSE;row.recognitionDelay=score.recognitionDelay;
                row.firstDecision=score.firstDecision;row.firstDecisionDelay=score.firstDecisionDelay;
                if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
                confusion(label,score.finalPrediction,v)=confusion(label,score.finalPrediction,v)+1;
                if v==1 && g==1 && seed==seeds(1)
                    examples{label}=struct('data',data,'result',result);
                end
            end
        end
    end
    C=confusion(:,:,v);fprintf('%-30s final accuracy %.1f%% (%d/%d), %.1fs\n', ...
        variants{v},100*trace(C)/sum(C,'all'),trace(C),sum(C,'all'),toc(clock));
end
trials=struct2table(rows);writetable(trials,fullfile(outDir,'trial_metrics.csv'));
summary=table();
for v=1:numel(variants)
    group=trials(trials.variant==string(variants{v}),:);N=height(group);
    correct=sum(group.prediction==group.label);[lo,hi]=wilson(correct,N);
    recall=diag(confusion(:,:,v))./sum(confusion(:,:,v),2);
    delays=group.recognitionDelay(isfinite(group.recognitionDelay));medianDelay=NaN;
    if ~isempty(delays),medianDelay=median(delays);end
    summary=[summary;table(string(variants{v}),N,correct,correct/N,lo,hi, ...
        recall(1),recall(2),recall(3),mean(group.activeAccuracy),mean(group.activeCoverage), ...
        mean(isfinite(group.recognitionDelay)),medianDelay,mean(group.positionRMSE), ...
        'VariableNames',{'variant','trials','correct','accuracy','wilsonLow','wilsonHigh', ...
        'recallStraight','recallLeft','recallRight','meanActiveAccuracy','meanActiveCoverage', ...
        'recognitionRateCTT16','medianRecognitionDelay','meanPositionRMSE'})]; %#ok<AGROW>
end
writetable(summary,fullfile(outDir,'recognition_summary.csv'));disp(summary);
audit=geometryAudit(cfg);writetable(audit,fullfile(outDir,'geometry_audit.csv'));
metadata=reproduction_metadata(cfg);
metadata.experiment='Common-prior four-observation reference and physical maneuver validation';
metadata.probabilityModel='Printed six-state equations (9)-(21), common-prior block reference';
metadata.configurations=variants;metadata.geometryColumns={'speed','radius','distance','lateral'};
metadata.seedSplit='Development smoke seed 9001; fixed held-out noise seeds 10001 onward';
metadata.scope='Three declared synthetic negative-x geometries, no claim of full-road generalization';
save(fullfile(outDir,'paper_alignment.mat'),'cfg','seeds','geometry','variants','variantConfigs','trials','summary','confusion','examples','audit','metadata');
plotExamples(examples,outDir);plotConfusion(confusion,variants,outDir);plotComparison(summary,outDir);
fprintf('PAPER_ALIGNMENT_VALIDATION_COMPLETE: %d held-out physical trajectories\n',height(trials));

function [lo,hi]=wilson(k,n)
z=1.95996398454005;p=k/n;center=(p+z^2/(2*n))/(1+z^2/n);
half=z*sqrt(p*(1-p)/n+z^2/(4*n^2))/(1+z^2/n);lo=center-half;hi=center+half;
end

function T=geometryAudit(cfg)
x=[atan2(25,-100);0;-100;25;-8;2];step=[.02 .01 .005];rows=[];
for h=step
 c=cfg;c.dT=h;
 for variant={'printed','minus_sign_diagnostic'}
  c.paper.angleVariant=variant{1};o=paper_imm_ekf('model',x,1,c);
  angle=atan2(o{1}(4),o{1}(3));change=atan2(sin(angle-x(1)),cos(angle-x(1)));
  modelChange=atan2(sin(o{1}(1)-x(1)),cos(o{1}(1)-x(1)));
  r=struct('variant',string(variant{1}),'deltaT',h,'angleIncrement',modelChange, ...
      'positionAngleIncrement',change,'absoluteMismatch',abs(modelChange-change));
  rows=[rows;r]; %#ok<AGROW>
 end
end
T=struct2table(rows);
end

function plotExamples(examples,outDir)
names={'Straight','Left','Right'};
f=figure('Visible','off','Color','white','Position',[100 100 1200 360]);
for label=1:3
 e=examples{label};t=e.data.t(:);p=reshape(e.result.p,3,[]);
 subplot(1,3,label);plot(t,p','LineWidth',1.1);hold on;grid on;ylim([0 1]);
 xline(e.data.scenario.preTime,':k','Maneuver onset');
 xlabel('Time (s)');ylabel('Model probability');title(names{label});
end
legend(names,'Location','best');sgtitle('Printed equations + common-prior blocks: G1, held-out seed 10001');
exportgraphics(f,fullfile(outDir,'maneuver_probabilities.png'),'Resolution',160);close(f);
f=figure('Visible','off','Color','white','Position',[100 100 650 500]);
hold on;grid on;axis equal;
plot(0,0,'kp','MarkerSize',14,'MarkerFaceColor','k','DisplayName','Serving gNB');
for label=1:3
 e=examples{label};p=reshape(e.data.position,2,[]);plot(p(1,:),p(2,:),'LineWidth',1.7,'DisplayName',names{label});
end
xlabel('Relative x (m)');ylabel('Relative y (m)');title('Physical paths: incoming heading west, vehicle above gNB');legend('Location','best');
exportgraphics(f,fullfile(outDir,'validation_geometry.png'),'Resolution',160);close(f);
end

function plotConfusion(C,variants,outDir)
names={'Straight','Left','Right'};
f=figure('Visible','off','Color','white','Position',[100 100 1200 640]);
for v=1:numel(variants)
 subplot(2,3,v);percentage=100*C(:,:,v)./sum(C(:,:,v),2);imagesc(percentage,[0 100]);axis square;
 xticks(1:3);yticks(1:3);xticklabels(names);yticklabels(names);xlabel('Predicted');ylabel('True');
 title(strrep(variants{v},'_',' '),'FontSize',10);
 for i=1:3,for j=1:3
  color='w';if percentage(i,j)>=45,color='k';end
  text(j,i,sprintf('%.0f%%\n(%d)',percentage(i,j),C(i,j,v)),'HorizontalAlignment','center','Color',color);
 end,end
end
colormap(parula);sgtitle('Final block argmax; rows are true physical maneuvers');
exportgraphics(f,fullfile(outDir,'confusion_matrices.png'),'Resolution',160);close(f);
end

function plotComparison(summary,outDir)
f=figure('Visible','off','Color','white','Position',[100 100 1000 460]);
x=1:height(summary);bar(x,100*summary.accuracy);hold on;grid on;
errorbar(x,100*summary.accuracy,100*(summary.accuracy-summary.wilsonLow), ...
    100*(summary.wilsonHigh-summary.accuracy),'.k');ylim([0 105]);
xticks(x);xticklabels(strrep(summary.variant,'_',' '));xtickangle(15);
ylabel('Final maneuver accuracy (%)');title('Held-out noise trials in declared geometries; 95% Wilson intervals');
exportgraphics(f,fullfile(outDir,'accuracy_comparison.png'),'Resolution',160);close(f);
end
