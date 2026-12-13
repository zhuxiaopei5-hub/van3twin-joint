%PLOT_TARGET_RESULTS Fixed-margin scientific plots from completed data.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results_target_repair');
font='Liberation Sans';colors=[0 .35 .70;.85 .33 .10;.30 .35 .40];
D=load(fullfile(out,'development','known_failures.mat'));
for ds=1:2
 before=D.traces{ds,1};after=D.traces{ds,3};dist=D.traces{ds,4};
 if ds==1,name='synthetic';else,name='osm';end
 fig=newFigure(14,8);header(fig,[upper(name) ' known failure, CTT=16: Previous (blue), Guarded (orange), DIST (dashed gray)'],font);
 ax=axes(fig,'Position',[.11 .56 .84 .30]);set(ax,'ColorOrder',colors);hold(ax,'on');
 stairs(ax,before.rec.t,before.rec.serv,'LineWidth',1.1);stairs(ax,after.rec.t,after.rec.serv,'LineWidth',1.4);stairs(ax,dist.rec.t,dist.rec.serv,'--','LineWidth',1.1);
 ylabel(ax,'Serving gNB');style(ax,font);
 ax=axes(fig,'Position',[.11 .13 .84 .31]);set(ax,'ColorOrder',colors);hold(ax,'on');
 plot(ax,before.rec.t,before.rec.snr,'LineWidth',.8);plot(ax,after.rec.t,after.rec.snr,'LineWidth',1.1);plot(ax,dist.rec.t,dist.rec.snr,'--','LineWidth',.8);
 ylabel(ax,'SNR (dB)');xlabel(ax,'Time (s)');style(ax,font);
 print(fig,fullfile(out,'development',[name '_recovery_timeline.png']),'-dpng','-r150');close(fig);
end
positions={[.11 .58 .35 .28],[.60 .58 .35 .28],[.11 .13 .35 .28],[.60 .13 .35 .28]};
fields={'BER','throughputMbps','interruptionPercent','poorSeconds'};
titles={'BER','Throughput (Mbps)','Interruption (%)','Mean poor connected time (s)'};
for dataset={'synthetic','osm'}
 name=dataset{1};folder=fullfile(out,'full_routes',name);file=fullfile(folder,'all_results.mat');if ~exist(file,'file'),continue;end
 S=load(file);fig=newFigure(14,9);header(fig,[upper(name) ': Previous (blue), Guarded (orange), DIST (dashed gray)'],font);
 for panel=1:4
  ax=axes(fig,'Position',positions{panel});set(ax,'ColorOrder',colors);hold(ax,'on');v=S.M.(fields{panel});
  if panel==1,set(ax,'YScale','log');v=max(v,1e-8);end
  plot(ax,S.Ks,v(4,:),'-o','LineWidth',1.3,'MarkerSize',6);plot(ax,S.Ks,v(5,:),'-s','LineWidth',1.3,'MarkerSize',6);plot(ax,S.Ks,v(3,:),'--^','LineWidth',1.3,'MarkerSize',6);
  xticks(ax,S.Ks);xlim(ax,[-1 33]);xlabel(ax,'CTT');title(ax,titles{panel},'FontName',font,'FontSize',12,'Interpreter','none');style(ax,font);
  if panel==1
   data=v(3:5,:);low=min(data,[],'all')*.75;high=max(data,[],'all')*1.5;ylim(ax,[low high]);
   powers=ceil(log10(low)):floor(log10(high));yticks(ax,10.^powers);yticklabels(ax,compose('1e%d',powers));
  end
 end
 print(fig,fullfile(folder,'before_after.png'),'-dpng','-r150');
 print(fig,fullfile(folder,'before_after.pdf'),'-dpdf','-painters');close(fig);
end
fprintf('TARGET_RESULT_FIGURES_COMPLETE\n');

function fig=newFigure(width,height)
fig=figure('Visible','off','Color','w','Units','inches','Position',[0 0 width height], ...
 'PaperUnits','inches','PaperSize',[width height],'PaperPosition',[0 0 width height]);
end
function style(ax,font)
set(ax,'FontName',font,'FontSize',11,'TickLabelInterpreter','none','Box','on','GridAlpha',.18);grid(ax,'on');
end
function header(fig,label,font)
annotation(fig,'textbox',[.11 .95 .84 .03],'String',label,'FontName',font,'FontSize',11, ...
 'FontWeight','bold','HorizontalAlignment','left','Interpreter','none','EdgeColor','none');
end
