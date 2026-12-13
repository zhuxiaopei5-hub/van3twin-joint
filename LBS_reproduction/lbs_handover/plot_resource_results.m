%PLOT_RESOURCE_RESULTS Scientific plots of the explicit resource contract.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'));
out=fullfile(root,'results_resource_ablation','full_routes');font='Liberation Sans';
V=load(fullfile(root,'results_resource_ablation','validation','validation.mat'));cfg=V.cfg;s=paper_resource_schedule(cfg);
fig=newFig();header(fig,'Frame ledger: PDSCH at0-5ms, SS at10-15ms; circles=radar, triangle=RSRP available',font);
ax=axes(fig,'Position',[.15 .59 .77 .27]);t=(0:159)'*cfg.slot;
drx=mod(t+1e-12,.010)<.005-1e-12;ss=t>=.010 & t<.015;
dl=cfg.tddPattern(mod((0:159)',10)+1)=='D';dl=dl(:);
imagesc(ax,(t+cfg.slot/2)*1e3,1:4,[drx';ss';dl';s(1).mask']);colormap(ax,[1 1 1;.15 .55 .55]);
set(ax,'YTick',1:4,'YTickLabel',{'DRX-On','SS window','TDD D','PDSCH data'},'YDir','reverse');hold(ax,'on');
plot(ax,cfg.measOffsets*1e3,4.8*ones(1,4),'o','Color',[.1 .5 .1],'MarkerFaceColor',[.1 .5 .1]);
plot(ax,cfg.resource.a3MeasurementPhase*1e3,4.8,'^','Color',[.7 .1 .1],'MarkerFaceColor',[.7 .1 .1]);
ylim(ax,[.5 5.2]);xlim(ax,[0 20]);xticks(ax,0:2.5:20);xlabel(ax,'Time (ms)');style(ax,font);
ax=axes(fig,'Position',[.12 .16 .80 .27]);caps=[V.settings.capacityMbps(1:2),V.settings.onDurationAllSpecialUpperMbps,V.settings.capacityMbps(3),V.settings.paperProbabilityThroughputK16];
bar(ax,caps,'FaceColor',[.2 .5 .6]);xticks(ax,1:5);xticklabels(ax,{'Figure PDSCH','On D upper','On D+S upper','Always D upper','Published PROB'});
ylabel(ax,'Mbps');ylim(ax,[0 max(caps)*1.16]);title(ax,'Fixed-PHY scheduling ceilings and the published throughput','FontName',font,'FontSize',12);
style(ax,font);print(fig,fullfile(out,'resource_budget.png'),'-dpng','-r150');close(fig);

paper=readtable(fullfile(root,'assets','paper_reference','paper_targets.csv'),'TextType','string');
positions={[.11 .58 .35 .28],[.60 .58 .35 .28],[.11 .13 .35 .28],[.60 .13 .35 .28]};
colors=[0 .35 .70;.85 .33 .10;.30 .35 .40;.05 .05 .05;.5 .5 .5];
for dataset={'synthetic','osm'}
 name=dataset{1};folder=fullfile(out,name);S=load(fullfile(folder,'all_results.mat'));
 fig=newFig();header(fig,[upper(name) ': Original=blue, Full=orange, DIST=gray; published PROB=black dots, DIST=gray dots'],font);
 for panel=1:4
  ax=axes(fig,'Position',positions{panel});hold(ax,'on');set(ax,'ColorOrder',colors);allValues=[];
  metric=1;label='Data BER';paperMetric='BER';if panel==2,metric=2;label='Wall-clock throughput (Mbps)';paperMetric='throughputMbps';elseif panel==3,metric=3;label='Handover rate (/s)';paperMetric='handoverRate';elseif panel==4,metric=4;label='Wall interruption (%)';paperMetric='interruptionPercent';end
  for method=[4 8 3]
   values=reshape(S.averages(method,:,1,metric),1,[]);plot(ax,S.Ks,values,'-o','LineWidth',1.2,'MarkerSize',5);allValues=[allValues;values(:)]; %#ok<AGROW>
  end
  for method={'PROB','DIST'}
   mask=paper.algorithm==method{1} & paper.metric==paperMetric;values=paper.value(mask);plot(ax,paper.K(mask),values,':s','LineWidth',1.1,'MarkerSize',4);allValues=[allValues;values(:)]; %#ok<AGROW>
  end
  if panel==1
   set(ax,'YScale','log');positive=allValues(allValues>0);low=10^floor(log10(min(positive)));high=10^ceil(log10(max(positive)));
   ylim(ax,[low/1.05 high*1.05]);powers=round(log10(low)):round(log10(high));yticks(ax,10.^powers);yticklabels(ax,compose('1e%d',powers));
  else
   pad=max(1e-12,.08*(max(allValues)-min(allValues)));ylim(ax,[max(0,min(allValues)-pad),max(allValues)+pad]);
  end
  title(ax,label,'FontName',font,'FontSize',12,'Interpreter','none');xlabel(ax,'CTT');xticks(ax,S.Ks);xlim(ax,[-1 33]);style(ax,font);
 end
 print(fig,fullfile(folder,'resource_vs_paper.png'),'-dpng','-r150');close(fig);
 fig=newFig();header(fig,[upper(name) ': CTT16 incremental ablation, unchanged scene seeds and radio/filter parameters'],font);
 labels={'Original','Map','Motion','Recovery','Full'};k=find(S.Ks==16);
 for panel=1:4
  ax=axes(fig,'Position',positions{panel});hold(ax,'on');metric=1;label='Data BER';
  if panel==2,metric=2;label='Wall-clock throughput (Mbps)';elseif panel==3,metric=8;label='Mean handovers';elseif panel==4,metric=9;label='Mean ping-pong events';end
  v=reshape(S.averages(4:8,k,1,metric),1,[]);
  if panel==1
   v=max(v,1e-10);plot(ax,1:5,v,'-o','LineWidth',1.4);set(ax,'YScale','log');low=10^floor(log10(min(v)));high=10^ceil(log10(max(v)));
   ylim(ax,[low/1.05 high*1.05]);powers=round(log10(low)):round(log10(high));yticks(ax,10.^powers);yticklabels(ax,compose('1e%d',powers));
  else,bar(ax,v,'FaceColor',[.2 .5 .6]);ylim(ax,[0 max(1e-6,max(v))*1.15]);end
  xticks(ax,1:5);xticklabels(ax,labels);title(ax,label,'FontName',font,'FontSize',12);style(ax,font);
 end
 print(fig,fullfile(folder,'ablation_k16.png'),'-dpng','-r150');close(fig);
end
fprintf('RESOURCE_FIGURES_COMPLETE\n');

function fig=newFig()
fig=figure('Visible','off','Color','w','Units','inches','Position',[0 0 14 9], ...
 'PaperUnits','inches','PaperSize',[14 9],'PaperPosition',[0 0 14 9]);
end
function style(ax,font)
set(ax,'FontName',font,'FontSize',10,'TickLabelInterpreter','none','Box','on','GridAlpha',.18);grid(ax,'on');
end
function header(fig,label,font)
annotation(fig,'textbox',[.11 .95 .84 .03],'String',label,'FontName',font,'FontSize',10, ...
 'FontWeight','bold','HorizontalAlignment','left','Interpreter','none','EdgeColor','none');
end
