function audit_forecasts(runId)
% Offline diagnostic only: completed traces never feed back into a trial.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);innovation_setup();
out=fullfile(root,'experiments/pilot',runId);datasets={'synthetic','osm'};rows=struct([]);
for d=1:2
 a=load(fullfile(out,[datasets{d} '_r123456'],'checkpoint.mat'),'traces','c');
 for route=1:6,for reg=1:3
  r=a.traces{route,reg,3};S=r.segments;
  for j=1:numel(r.plans)
   q=r.plans(j);st=q.publicState;h=[.1 .25 .5 1];t=st.time+h;
   [positions,spread]=innovation_motion_path(st,h);
   b=innovation_public_predict(q.beliefAtDecision,positions,t,st.G,st.psi,a.c,spread);
   for cell=1:size(st.G,1)
    distance=max(4,sqrt(sum((positions-st.G(cell,1:2).').^2,1)+(a.c.hUE-st.G(cell,3))^2));
    level=hypot(b.levelStd(cell,:),21/log(10)*spread./distance);b.std(cell,:)=hypot(level,b.fadingStd(cell,:));
   end
   for k=1:numel(h)
    if t(k)>=S(end,2),continue;end
    ix=find(S(:,1)<=t(k)+1e-10 & S(:,2)>t(k)+1e-10,1);if isempty(ix),continue;end
    cell=S(ix,3);if cell~=st.serving || ~isfinite(q.beliefAtDecision.time(cell)),continue;end
    mu=b.mean(cell,k);sd=b.std(cell,k);snr=S(ix,4);
    row=struct('dataset',string(datasets{d}),'regime',string(a.c.innovation.pilotRegimes{reg}),'route',route, ...
     'decisionTime',st.time,'horizonSeconds',h(k),'meanDB',mu,'stdDB',sd,'realizedDB',snr, ...
     'absoluteErrorDB',abs(snr-mu),'covered95',abs(snr-mu)<=1.96*sd, ...
     'falseUsable',mu>=11 && snr<8);
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
   end
  end
 end,end
end
T=struct2table(rows);writetable(T,fullfile(out,'forecast_checks.csv'));summary=struct([]);
for d=1:2,for h=[.1 .25 .5 1]
 q=T(T.dataset==string(datasets{d}) & T.horizonSeconds==h,:);
 row=struct('dataset',string(datasets{d}),'horizonSeconds',h,'samples',height(q), ...
  'coverage95',mean(q.covered95),'meanAbsoluteErrorDB',mean(q.absoluteErrorDB), ...
  'maximumAbsoluteErrorDB',max(q.absoluteErrorDB),'falseUsableCount',sum(q.falseUsable));
 if isempty(summary),summary=row;else,summary(end+1)=row;end %#ok<AGROW>
end,end
writetable(struct2table(summary),fullfile(out,'forecast_summary.csv'));disp(struct2table(summary));
fprintf('OFFLINE_FORECAST_AUDIT_COMPLETE: descriptive same-serving-cell traces, not independent samples or a safety certificate\n');
end
