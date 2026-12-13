%DIAGNOSE_PAPER_ROUTES Localize the observed BER gap without changing policy.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'), ...
 fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
C=load(fullfile(root,'results_original_reference','routes','synthetic_nmc20','checkpoint.mat'));
cfg=C.c;S=load(fullfile(root,'results','L3_phy_lut.mat'));phy=S.phy;sc=build_scenario(cfg);k=find(C.Ks==16);
differences=zeros(6,20);routeRows=struct([]);
for route=1:6
 a=zeros(20,1);b=a;
 for j=1:20,a(j)=C.records{4,k,route,j}.meanBER;b(j)=C.records{3,k,route,j}.meanBER;end
 differences(route,:)=a-b;row=struct('route',route,'originalBER',mean(a),'distanceBER',mean(b),'difference',mean(a-b));
 if isempty(routeRows),routeRows=row;else,routeRows(end+1)=row;end %#ok<SAGROW>
end
[~,worst]=max(differences(:));[route,index]=ind2sub(size(differences),worst);seed=40000+100*route+index;
geo=precompute_route(sc,cfg,route,seed);original=simulate_paper_handover(geo,sc,cfg,phy,16,true);
distance=simulate_route(geo,sc,cfg,phy,'DIST',16,0,true);
assert(isequaln(rmfield(original,'rec'),C.records{4,k,route,index}));
segments=original.rec.segments;boundBER=0;connected=0;outByCell=zeros(sc.nG,1);
for j=1:size(segments,1)
 serving=segments(j,3);if serving==0,continue;end
 duration=segments(j,2)-segments(j,1);l=min(geo.nb,floor((segments(j,1)+1e-10)/cfg.dT)+1);
 h=double(geo.h_snr(:,serving,l));snr=10*log10(max(norm(h)^2,1e-10));
 snr=min(max(snr,phy.snr_dB(1)),phy.snr_dB(end));ber=interp1(phy.snr_dB,phy.ber,snr);
 boundBER=boundBER+duration*ber;connected=connected+duration;
 if segments(j,6)>1e-2,outByCell(serving)=outByCell(serving)+duration;end
end
active=original.rec.originalActive;X=original.rec.localState(:,active);
angle=X(1,:)-atan2(X(4,:),X(3,:));angle=abs(atan2(sin(angle),cos(angle)))*180/pi;
obs=all(isfinite(original.rec.estimatedPosition),1);truth=reshape(geo.pos,2,[]);
error=original.rec.estimatedPosition(:,obs)-truth(:,obs);
summary=struct('dataset','synthetic','route',route,'seed',seed,'K',16,'originalBER',original.meanBER, ...
 'distanceBER',distance.meanBER,'sameServingCellsPerfectCSI_BER',boundBER/connected, ...
 'originalEvents',original.events,'distanceEvents',distance.events,'positionRMSE',sqrt(mean(sum(error.^2,1))), ...
 'medianAngleStatePositionDisagreementDegrees',median(angle),'maxAngleStatePositionDisagreementDegrees',max(angle), ...
 'highBERDurationByServingCell',outByCell,'scope','Worst paired K16 case selected only for diagnosis; perfect-CSI bound is offline scoring and never enters policy');
out=fullfile(root,'results_original_reference','route_diagnosis');if ~exist(out,'dir'),mkdir(out);end
writetable(struct2table(routeRows),fullfile(out,'synthetic_per_route_k16.csv'));
fid=fopen(fullfile(out,'worst_case_summary.json'),'w');fprintf(fid,'%s\n',jsonencode(summary,PrettyPrint=true));fclose(fid);
save(fullfile(out,'worst_case_traces.mat'),'summary','original','distance','cfg','route','seed');
fig=figure('Visible','off','Position',[70 70 1150 800]);tiledlayout(3,1,'TileSpacing','loose','Padding','loose');
nexttile;stairs(original.rec.t,original.rec.serv,'LineWidth',1.1);hold on;stairs(distance.rec.t,distance.rec.serv,'--','LineWidth',1.1);
ylabel('Serving gNB');legend({'Printed model','Distance'},'Location','northwest','FontSize',9);grid on;
title(sprintf('Diagnostic only: synthetic route %d, seed %d, CTT=16',route,seed));
nexttile;plot(original.rec.t,original.rec.snr,'LineWidth',1);hold on;plot(distance.rec.t,distance.rec.snr,'--','LineWidth',1);
ylabel('SNR (dB)');grid on;
nexttile;plot(original.rec.measurementT,original.rec.p.','LineWidth',1);ylabel('Raw model probability');xlabel('Time (s)');ylim([0 1]);grid on;
legend({'Straight','Left','Right'},'Location','northeast','FontSize',9);
exportgraphics(fig,fullfile(out,'worst_case_timeline.png'),'Resolution',160);close(fig);
disp(struct2table(routeRows));disp(summary);fprintf('ORIGINAL_ROUTE_DIAGNOSIS_COMPLETE\n');
