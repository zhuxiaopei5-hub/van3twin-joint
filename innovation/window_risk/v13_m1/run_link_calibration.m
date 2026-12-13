function run_link_calibration()
% Calibrate fading from independent OBSERVATIONS, without policy outcomes.
e=innovation_setup();rows=struct([]);variances=[];timer=tic;
for d=1:2
 c=e.cfg;dataset='synthetic';
 if d==2,dataset='osm';c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(e.reference,'results_osm/osm_raytrace_cache.mat'));
 else,sc=build_scenario(c);end
 for route=1:6
  seed=720000+(d-1)*6+route;
  if d==1,original=precompute_route(sc,c,route,seed);else,original=precompute_route_osm(sc,rt,c,route,seed);end
  for reg=1:3
   regime=c.innovation.pilotRegimes{reg};geo=prepare_resource_scene(innovation_stress_scene(original,c,regime),sc);
   r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,'OFF',seed);reports=r.broker.reports;
   for site=1:sc.nG
    q=reports([reports.cell]==site & strcmp({reports.type},'serving') & [reports.valid]);
    if isempty(q),continue;end
    t=[q.acquiredTime];value=[q.snr];R=[q.variance];distance=zeros(size(t));
    for j=1:numel(q)
     distance(j)=max(4,norm([q(j).position;c.hUE]-sc.gNB(site,:).'));
     row=struct('dataset',string(dataset),'regime',string(regime),'route',route,'seed',seed, ...
      'cell',site,'acquiredTime',t(j),'deliveryTime',q(j).deliveryTime,'snr',value(j),'distance',distance(j),'variance',R(j));
     if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
    end
    normalized=value+21*log10(distance);
    for j=1:12:numel(q)-15
     ix=j:j+15;if any(diff(t(ix))>2.1*c.dT),continue;end
     delta=diff(normalized(ix));mad=median(abs(delta-median(delta)));
     v=max(1,(1.4826*mad)^2/2-mean(R(ix)));variances(end+1)=v; %#ok<AGROW>
    end
   end
   fprintf('LINK_CALIBRATION %s route%d seed%d %s reports%d\n',dataset,route,seed,regime,numel(reports));
  end
 end
end
folder=fullfile(e.root,'experiments/calibration');observations=fullfile(folder,'link_observations.csv');writetable(struct2table(rows),observations);
v=sort(variances);prior=v(max(1,ceil(.90*numel(v))));
model=struct('fadingPriorVariance',prior,'windows',numel(v),'reports',numel(rows), ...
 'windowReports',16,'selectionQuantile',.90,'syntheticSeeds',[720001 720006],'osmSeeds',[720007 720012], ...
 'observationSha256',innovation_file_sha256(observations), ...
 'method','90th percentile of within-window robust first-difference fading variance for initially unclassified neighbours, subtracting reported measurement noise; numerical fit uses only calibration reports', ...
 'elapsedSeconds',toc(timer));
fid=fopen(fullfile(folder,'link_model.json'),'w');fprintf(fid,'%s\n',jsonencode(model,PrettyPrint=true));fclose(fid);
fprintf('LINK_MODEL_CALIBRATED fadingStd=%.4f windows=%d reports=%d elapsed=%.1f\n',sqrt(prior),numel(v),numel(rows),toc(timer));
end
