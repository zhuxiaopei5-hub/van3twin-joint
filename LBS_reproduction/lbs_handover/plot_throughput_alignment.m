%PLOT_THROUGHPUT_ALIGNMENT Scientific figures from checked saved tables.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results_throughput_alignment','full_routes');
A=readtable(fullfile(out,'profile_means.csv'),'TextType','string');
P=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');
set(groot,'defaultAxesFontName','Liberation Sans','defaultTextFontName','Liberation Sans');
target=P.value(P.metric=="throughputMbps" & P.algorithm=="PROB" & P.K==16);
profiles=["split_cdm2_s0","split_cdm2_s10","on_reuse_cdm2_s0","on_ssb_prb_cdm2_s6","on_ssb_prb_cdm2_s10","always_active_cdm2_s0"];
values=zeros(6,2);
for i=1:6,for g=1:2
 name=replace(profiles(i),"cdm2","cdm"+g);q=A(A.dataset=="osm" & A.method=="original" & A.K==16 & A.profile==name,:);values(i,g)=q.capacityMbps;
end,end
f=figure('Visible','off','Color','white','Position',[0 0 1250 720]);
ax=axes(f,'Position',[.10 .17 .86 .66]);hold(ax,'on');bar(ax,values,'grouped');
plot(ax,[.4 6.6],[target target],'k--','LineWidth',1.5);
set(ax,'XTick',1:6,'XTickLabel',{'split D','split S10','On full SSB slot','On SSB+S6','On SSB+S10','active D'},'FontSize',12,'YLim',[0 540],'XLim',[.4 6.6]);
yl=ylabel(ax,'No-error payload capacity (Mbps)');set(yl,'Units','normalized','Position',[-.065 .5 0]);grid(ax,'on');
annotation(f,'textbox',[.10 .87 .85 .08],'String','Fixed NR PHY: separating window reuse, CDM groups and special-slot payload', ...
 'EdgeColor','none','FontSize',17,'FontWeight','bold','Interpreter','none');
annotation(f,'textbox',[.12 .04 .83 .07],'String','Left: CDM1. Right: CDM2. Dashed: paper PROB K16. SSB+S6/S10 share only a 20PRB x4-symbol SSB.', ...
 'EdgeColor','none','FontSize',12,'Interpreter','none');
print(f,fullfile(out,'capacity_decomposition.png'),'-dpng','-r150');close(f);
for dataset=["synthetic","osm"]
 f=figure('Visible','off','Color','white','Position',[0 0 1380 760]);
 methods=["A3_1dB","A3_3dB","DIST","original"];paperNames=["A3_1dB","A3_3dB","DIST","PROB"];
 shown=["split_cdm2_s0","on_ssb_prb_cdm1_s6","on_ssb_prb_cdm1_s10"];values=zeros(4,4);
 for m=1:4
  values(m,1)=P.value(P.metric=="throughputMbps" & P.algorithm==paperNames(m) & P.K==16);
  for p=1:3,q=A(A.dataset==dataset & A.method==methods(m) & A.K==16 & A.profile==shown(p),:);values(m,p+1)=q.throughputMbps;end
 end
 ax=axes(f,'Position',[.09 .17 .86 .66]);hold(ax,'on');bars=bar(ax,values,'grouped');
 colors=[.2 .2 .2;.2 .5 .8;.85 .5 .12;.3 .65 .4];for b=1:4,bars(b).FaceColor=colors(b,:);end
 set(ax,'XTick',1:4,'XTickLabel',{'A3 1dB','A3 3dB','DIST','PROB original'},'FontSize',13,'YLim',[0 280],'XLim',[.4 4.6]);
 yl=ylabel(ax,'Successful whole-block payload / wall time (Mbps)');set(yl,'Units','normalized','Position',[-.065 .5 0]);grid(ax,'on');
 annotation(f,'textbox',[.09 .87 .86 .07],'String',char(upper(dataset)+": paper throughput and paired conditional resource replays (K16)"), ...
  'EdgeColor','none','FontSize',17,'FontWeight','bold','Interpreter','none');
 labels={'Paper Fig.9','Prior split / CDM2 / S0','SSB-share / CDM1 / S6','SSB-share / CDM1 / S10'};
 for b=1:4
  x=.09+(b-1)*.22;annotation(f,'rectangle',[x .075 .013 .02],'FaceColor',colors(b,:),'EdgeColor','none');
  annotation(f,'textbox',[x+.018 .055 .205 .06],'String',labels{b},'EdgeColor','none','FontSize',11,'Interpreter','none');
 end
 print(f,fullfile(out,char(dataset+"_throughput_vs_paper.png")),'-dpng','-r150');close(f);
end
f=figure('Visible','off','Color','white','Position',[0 0 1380 720]);
colors=[.15 .45 .75;.85 .35 .15];styles={':','--','-','-.'};symbols=[6 10 14 14];
for g=1:2
 ax=axes(f,'Position',[.08+(g-1)*.49 .18 .41 .64]);hold(ax,'on');
 for j=1:4
  suffix='';if j==4,suffix='_ssb';end
  C=load(fullfile(root,'results_throughput_alignment','phy','calibration',sprintf('cdm%d_symbols%d%s.mat',g,symbols(j),suffix)));
  V=load(fullfile(root,'results_throughput_alignment','phy','validation',sprintf('cdm%d_symbols%d%s.mat',g,symbols(j),suffix)));
  plot(ax,C.result.phy.snr_dB,C.result.phy.bler,styles{j},'Color',colors(g,:),'LineWidth',1.8);
  plot(ax,V.result.snrs,V.result.phy.bler,'o','Color',colors(g,:),'MarkerFaceColor','white','MarkerSize',6);
 end
 xlim(ax,[7.8 11.2]);ylim(ax,[-.04 1.04]);grid(ax,'on');set(ax,'FontSize',12);
 xlabel(ax,'SNR (dB)');yl=ylabel(ax,'Transport-block CRC failure probability');set(yl,'Units','normalized','Position',[-.095 .5 0]);title(ax,sprintf('CDM groups without data = %d',g));
end
annotation(f,'textbox',[.08 .89 .87 .07],'String','Actual NR decoding: allocation-specific calibration and independent validation', ...
 'EdgeColor','none','FontSize',17,'FontWeight','bold','Interpreter','none');
annotation(f,'textbox',[.08 .04 .87 .08],'String','Dotted: S6. Dashed: S10. Solid: D14. Dash-dot: D14 with SSB. Circles: independent 80-block validation; calibration uses 40 blocks.', ...
 'EdgeColor','none','FontSize',12,'Interpreter','none');
print(f,fullfile(out,'independent_phy_validation.png'),'-dpng','-r150');close(f);
fprintf('THROUGHPUT_FIGURES_COMPLETE\n');
