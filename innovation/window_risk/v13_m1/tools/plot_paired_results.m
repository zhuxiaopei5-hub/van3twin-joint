function plot_paired_results(runId,phase)
if nargin<2,phase='pilot';end
root=fileparts(fileparts(mfilename('fullpath')));out=fullfile(root,'experiments',phase,runId);
T=readtable(fullfile(out,'paired_differences.csv'),TextType='string');
datasets=["synthetic" "osm"];regimes=["nominal" "margin6" "sensor_bias"];
baselines=["DIST" "full" "FIXED_PROBE"];metrics=["throughputMbps" "serviceOutageFraction"];
colors=[.00 .35 .62;.75 .35 .05;.35 .55 .30];
labels=strings(6,1);for d=1:2,for r=1:3,labels((d-1)*3+r)=datasets(d)+" / "+regimes(r);end,end
f=figure(Visible='off',Position=[100 100 1100 860],Color='w');tl=tiledlayout(f,2,1,TileSpacing='compact',Padding='compact');
for k=1:2
 ax=nexttile(tl);hold(ax,'on');h=gobjects(3,1);scale=1;if k==2,scale=100;end
 for j=1:3
  for d=1:2,for r=1:3
   q=T(T.dataset==datasets(d)&T.regime==regimes(r)&T.baseline==baselines(j)&T.metric==metrics(k),:);
   assert(height(q)==1);y=(d-1)*3+r+(j-2)*.19;
   plot(ax,[q.ciLow q.ciHigh]*scale,[y y],'-',Color=colors(j,:),LineWidth=1.5);
   h(j)=plot(ax,q.difference*scale,y,'o',Color=colors(j,:),MarkerFaceColor=colors(j,:),MarkerSize=5);
  end,end
 end
 xline(ax,0,'--',Color=[.35 .35 .35]);yticks(ax,1:6);yticklabels(ax,labels);ylim(ax,[.45 6.55]);set(ax,YDir='reverse',TickLabelInterpreter='none');grid(ax,'on');
 if k==1,xlabel(ax,'VALUE minus comparator: throughput (Mbps; higher is better)');
 else,xlabel(ax,'VALUE minus comparator: service-outage proportion (percentage points; lower is better)');end
 legend(ax,h,["DIST" "Current engineering" "Fixed probe: same budget cap"],Location='best');
end
title(tl,"Paired "+string(phase)+" "+string(runId)+": mean difference and 95% route-cluster CI");
subtitle(tl,'Six fixed routes per dataset; repeated development cases; model-based expected CRC delivery');
exportgraphics(f,fullfile(out,'paired_comparison.png'),Resolution=150);close(f);
fprintf('PAIRED_FIGURE_SAVED %s\n',fullfile(out,'paired_comparison.png'));
end
