function run_latency_calibration()
e=innovation_setup();cfg=e.cfg;sc=build_scenario(cfg);N=24;seconds=zeros(N,1);
for k=1:N
 st=struct('time',5+.02*mod(k,3),'serving',1,'position',[-4;0],'velocity',[12;0], ...
  'dtc',zeros(sc.nG,1),'K',16,'G',sc.gNB,'psi',sc.gNBpsi,'distanceCandidate',2, ...
  'spentProbeBits',0,'pendingProbe',false,'lastProbe',-inf(sc.nG,1));st.dtc(2)=8;
 b=predict_link_belief('init',sc.nG,cfg);b.time(1)=st.time-.01;b.delivery(1)=st.time-.005;
 b.position(:,1)=st.position;b.variance(1)=1;
 b.mean(1)=9+10*mod(k,3)-innovation_nominal_snr(st.position,sc.gNB(1,:),sc.gNBpsi(1),cfg);
 timer=tic;plan_information_handover(st,b,cfg,e.profile,e.bank);seconds(k)=toc(timer);
end
warm=seconds(4:end);assumed=max(.020,ceil((max(warm)*2+.005)/cfg.slot)*cfg.slot);
cache=innovation_report_fixture(cfg,e.profile,e.bank);guard=zeros(120,1);
cases=[8 13;30 -20;-10 25];
for k=1:numel(guard)
 pair=cases(1+mod(k-1,3),:);timer=tic;
 innovation_report_choice(cache,pair(1),pair(2),cfg);guard(k)=toc(timer);
end
reportDelay=max(.001,ceil((2*max(guard(10:end))+.0005)/cfg.slot)*cfg.slot);
r=struct('assumedComputeSeconds',assumed,'seconds',seconds,'coldMaximum',max(seconds(1:3)), ...
 'reportDecisionSeconds',reportDelay,'reportGuardSeconds',guard,'reportGuardColdMaximum',max(guard(1:9)), ...
 'reportGuardActions',size(cache.values,2),'reportGuardWarmMaximum',max(guard(10:end)), ...
 'warmMaximum',max(warm),'warmMean',mean(warm),'scope','Known-model synthetic fixtures; outcome-independent timing budget; not a hardware-independent real-time guarantee');
out=fullfile(e.root,'experiments','calibration','runtime_budget.json');fid=fopen(out,'w');fprintf(fid,'%s\n',jsonencode(r,PrettyPrint=true));fclose(fid);
fprintf('RUNTIME_CALIBRATED budget=%.6fs warmMax=%.6fs warmMean=%.6fs reportDelay=%.6fs\n',assumed,max(warm),mean(warm),reportDelay);
end
