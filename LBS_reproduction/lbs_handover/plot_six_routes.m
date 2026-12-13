function plot_six_routes(Ks,M,labels,r,dataset,outDir)
%PLOT_SIX_ROUTES Saved-data figures with reserved label and legend margins.
x=1:numel(Ks);colors=lines(4);
f=figure('Visible','off','Color','w','Position',[50 50 1150 760]);
positions=[.10 .61 .35 .28;.61 .61 .35 .28;.10 .22 .35 .28;.61 .22 .35 .28];
fields={'rate','intPct','berOut2','thr'};names={'Handovers / second','Interruption (%)','BER outage (%)','Throughput (Mbps)'};
for p=1:4
 ax=axes(f,'Position',positions(p,:));Y=M.(fields{p});if p==3,Y=100*Y;end
 hold(ax,'on');for a=1:4,plot(ax,x,Y(a,:),'-o','Color',colors(a,:),'LineWidth',1.4,'MarkerSize',4);end
 formatAxes(ax,Ks,x);ylabelItem=ylabel(ax,names{p});ylabelItem.Units='normalized';ylabelItem.Position=[-.20 .5 0];
 lim=ylim(ax);pad=.06*max(diff(lim),eps);ylim(ax,[max(0,lim(1)-pad),lim(2)+pad]);
end
manualLegend(f,[.10 .025 .86 .10],labels,colors,2);
sgtitle(['Paired six-route experiment: ',dataset,'; geometric extension'],'FontName','DejaVu Sans','FontSize',13);
exportgraphics(f,fullfile(outDir,'route_metrics.png'),'Resolution',160);close(f);
f=figure('Visible','off','Color','w','Position',[50 50 950 520]);
ax=axes(f,'Position',[.12 .28 .82 .59]);hold(ax,'on');set(ax,'YScale','log');
for a=1:4,plot(ax,x,max(M.ber(a,:),1e-12),'-o','Color',colors(a,:),'LineWidth',1.4);end
formatAxes(ax,Ks,x);ylim(ax,[max(min(M.ber,[],'all')/1.3,1e-12),max(M.ber,[],'all')*1.3]);
y=ylabel(ax,'Mean BER');y.Units='normalized';y.Position=[-.10 .5 0];
manualLegend(f,[.12 .025 .82 .13],labels,colors,2);sgtitle(['Six-route BER: ',dataset],'FontName','DejaVu Sans','FontSize',13);
exportgraphics(f,fullfile(outDir,'route_ber.png'),'Resolution',160);close(f);
f=figure('Visible','off','Color','w','Position',[50 50 1150 660]);
ax=axes(f,'Position',[.09 .60 .71 .29]);hold(ax,'on');
for a=1:3,plot(ax,r.rec.measurementT,r.rec.p(a,:),'Color',colors(a,:),'LineWidth',1.2);end
for t=r.rec.hoT,xline(ax,t,':k');end
grid(ax,'on');ylim(ax,[0 1]);set(ax,'FontName','DejaVu Sans','FontSize',10);
y=ylabel(ax,'Intent confidence');y.Units='normalized';y.Position=[-.08 .5 0];
manualLegend(f,[.83 .66 .16 .16],{'Straight','Left','Right'},colors(1:3,:),1);
ax=axes(f,'Position',[.09 .14 .71 .29]);hold(ax,'on');
for a=1:3,plot(ax,r.rec.measurementT,r.rec.pKinematic(a,:),'Color',colors(a,:),'LineWidth',1.0);end
grid(ax,'on');ylim(ax,[0 1]);set(ax,'FontName','DejaVu Sans','FontSize',10);
xlabel(ax,'Time (s)');y=ylabel(ax,'IMM curvature posterior');y.Units='normalized';y.Position=[-.08 .5 0];
manualLegend(f,[.83 .22 .16 .16],{'CV','CCW turn','CW turn'},colors(1:3,:),1);
sgtitle(['Six-state extension Route 6, first fixed scene, K=16: ',dataset],'FontName','DejaVu Sans','FontSize',13);
exportgraphics(f,fullfile(outDir,'route6_trace.png'),'Resolution',160);close(f);
end

function formatAxes(ax,Ks,x)
grid(ax,'on');set(ax,'FontName','DejaVu Sans','FontSize',10);xlim(ax,[.75 numel(Ks)+.25]);
xticks(ax,x);xticklabels(ax,string(Ks));h=xlabel(ax,'TTT (x20ms) / CTT (counts)');h.Units='normalized';h.Position=[.5 -.18 0];
end

function manualLegend(f,position,labels,colors,nColumns)
ax=axes(f,'Position',position,'Visible','off');hold(ax,'on');xlim(ax,[0 1]);ylim(ax,[0 1]);
nRows=ceil(numel(labels)/nColumns);
for a=1:numel(labels)
 row=floor((a-1)/nColumns);col=mod(a-1,nColumns);yy=1-(row+.5)/nRows;xx=col/nColumns;
 plot(ax,xx+[.015 .06],yy*[1 1],'Color',colors(a,:),'LineWidth',1.5);
 if iscell(labels),label=labels{a};else,label=labels(a);end
 text(ax,xx+.08,yy,label,'FontName','DejaVu Sans','FontSize',10,'VerticalAlignment','middle','Interpreter','none');
end
end
