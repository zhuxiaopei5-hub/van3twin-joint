function audit_map_forecasts()
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup;
source=fullfile(fileparts(root),'v12','experiments/pilot/v12');rows=struct([]);
for dataset={'synthetic','osm'}
 a=load(fullfile(source,[dataset{1} '_r123456'],'checkpoint.mat'),'traces','c');c=a.c;c.innovation.mapPrior=true;c.innovation.publicMaps=e.cfg.innovation.publicMaps;
 for route=1:6,for reg=1:3
  r=a.traces{route,reg,3};S=r.segments;
  for j=1:numel(r.plans)
   q=r.plans(j);st=q.publicState;h=[.1 .25 .5 1];times=st.time+h;[positions,spread]=innovation_motion_path(st,h);
   old=predict_link_belief('predict',q.beliefAtDecision,positions,times,st.G,st.psi,c);
   new=innovation_public_predict(q.beliefAtDecision,positions,times,st.G,st.psi,c,spread);
   for k=1:numel(h)
    ix=find(S(:,1)<=times(k)+1e-10 & S(:,2)>times(k)+1e-10,1);if isempty(ix),continue;end
    cell=S(ix,3);if cell~=st.serving || ~isfinite(q.beliefAtDecision.time(cell)),continue;end
    snr=S(ix,4);o=old.mean(cell,k);n=new.mean(cell,k);
    row=struct('dataset',string(dataset{1}),'regime',string(c.innovation.pilotRegimes{reg}),'route',route,'horizon',h(k), ...
     'oldAbsoluteError',abs(snr-o),'newAbsoluteError',abs(snr-n),'oldFalseUsable',o>=11 && snr<8,'newFalseUsable',n>=11 && snr<8,'absoluteShift',abs(o-n));
    if isempty(rows),rows=row;else,rows(end+1)=row;end
   end
  end
 end,end
end
T=struct2table(rows);writetable(T,fullfile(root,'experiments/diagnostics/map_forecast_cases.csv'));summary=struct([]);
for dataset=["synthetic" "osm"],for reg=["nominal" "margin6" "sensor_bias"]
 q=T(T.dataset==dataset & T.regime==reg,:);s=struct('dataset',dataset,'regime',reg,'samples',height(q), ...
 'oldMeanAbsoluteError',mean(q.oldAbsoluteError),'newMeanAbsoluteError',mean(q.newAbsoluteError), ...
 'oldFalseUsable',sum(q.oldFalseUsable),'newFalseUsable',sum(q.newFalseUsable),'meanAbsoluteModelShift',mean(q.absoluteShift));
 if isempty(summary),summary=s;else,summary(end+1)=s;end
end,end
writetable(struct2table(summary),fullfile(root,'experiments/diagnostics/map_forecast_summary.csv'));disp(struct2table(summary));
end
