function run_latency_calibration()
e=innovation_setup();cfg=e.cfg;sc=build_scenario(cfg);N=30;seconds=zeros(N,1);report=zeros(N,1);
for k=1:N
 st=struct('time',5+.02*mod(k,3),'serving',1,'position',[-4;0],'velocity',[12;0], ...
  'dtc',zeros(sc.nG,1),'K',16,'G',sc.gNB,'psi',sc.gNBpsi,'distanceCandidate',2, ...
  'spentProbeBits',0,'pendingProbe',false,'lastProbe',-inf(sc.nG,1),'retentionHealthy',true, ...
  'positionStd',1.5,'velocityStd',2,'turnRate',.1*mod(k,3),'turnRateStd',.35);st.dtc(2)=8;
 m=innovation_motion('init');m.ready=true;m.position=st.position;m.velocity=st.velocity;m.time=st.time;
 m.positionStd=st.positionStd;m.velocityStd=st.velocityStd;m.turnRate=st.turnRate;m.turnRateStd=st.turnRateStd;
 st=innovation_public_state(st.time,st.serving,st.position,m,st.dtc,2,st.G,st.psi,0,false,st.lastProbe,-inf(sc.nG,1),true,cfg);
 st.vetoUntil(3)=st.time+.2;st.pastGaps=[st.time-.015 st.time-.005];
 b=predict_link_belief('init',sc.nG,cfg);
 for site=1:sc.nG
  b.time(site)=st.time-.02;b.delivery(site)=st.time-.005;b.position(:,site)=st.position;
  b.variance(site)=1+mod(site,4);b.fastVariance(site)=1+mod(k+site,9);
  level=9+10*mod(k+site,3);b.mean(site)=level-innovation_nominal_snr(st.position,sc.gNB(site,:),sc.gNBpsi(site),cfg);
 end
 st.retentionHealthy=mod(k,3)~=0;timer=tic;plan=plan_information_handover(st,b,cfg,e.profile,e.bank);seconds(k)=toc(timer);
 st.controlHold=cfg.innovation.reportDecisionDelay;st.retentionHealthy=mod(k,3)~=0;timer=tic;plan=replan_information_report(st,b,cfg,e.profile,e.bank,-10,25,2);report(k)=toc(timer);
end
warm=seconds(6:end);assumed=max(cfg.innovation.computeDelay,ceil((max(warm)*2+.005)/cfg.slot)*cfg.slot);
reportDelay=max(cfg.innovation.reportDecisionDelay,ceil((2*max(report(6:end))+.005)/cfg.slot)*cfg.slot);
cache=innovation_report_fixture(cfg,e.profile,e.bank);legacy=zeros(60,1);
for k=1:numel(legacy)
 timer=tic;[chosen,diagnostic]=innovation_report_choice(cache,8,13,cfg);legacy(k)=toc(timer); %#ok<ASGLU>
end
m=innovation_motion('init');m.ready=true;m.velocity=[12;0];m.time=1;m.positionStd=.2;m.velocityStd=.1;
belief=predict_link_belief('init',sc.nG,cfg);belief.time(2)=.8;belief.delivery(2)=.805;belief.position(:,2)=m.position;belief.variance(2)=1;
belief.mean(2)=25-innovation_nominal_snr(m.position,sc.gNB(2,:),sc.gNBpsi(2),cfg);dispatch=zeros(60,1);
for k=1:numel(dispatch)
 acquired=[.99;.99];if mod(k,2)==0,acquired(2)=.8;end
 timer=tic;quality=innovation_dispatch_quality(1,1,2,[20;mod(k,3)*10],acquired,m,sc.gNB(1:2,:),cfg,e.profile,e.bank);
 if strcmp(quality.status,'request'),certificate=innovation_link_certificate(1,1,2,m,belief,sc.gNB,sc.gNBpsi,cfg,e.profile,e.bank);end %#ok<NASGU>
 dispatch(k)=toc(timer);
end
headroom=zeros(60,1);
for k=1:60
 timer=tic;trigger=innovation_quality_headroom(belief,2,.81,sc.gNB,sc.gNBpsi,cfg,e.profile,e.bank);headroom(k)=toc(timer); %#ok<NASGU>
end
dispatchDelay=max(.001,ceil((2*max([dispatch(6:end);headroom(6:end)])+.0005)/cfg.slot)*cfg.slot);
r=struct('assumedComputeSeconds',assumed,'seconds',seconds,'coldMaximum',max(seconds(1:5)), ...
 'warmMaximum',max(warm),'warmMean',mean(warm),'reportDecisionSeconds',reportDelay,'reportReplanSeconds',report, ...
 'reportGuardSeconds',legacy,'reportGuardColdMaximum',max(report(1:5)),'reportGuardWarmMaximum',max(report(6:end)), ...
 'legacyReportWarmMaximum',max(legacy(6:end)),'dispatchDecisionSeconds',dispatchDelay,'dispatchSeconds',dispatch,'headroomSeconds',headroom, ...
 'scope','Outcome-independent public fixtures including fresh links, changing fading variance, turns and motion uncertainty; actual production deadlines also enforced');
out=fullfile(e.root,'experiments','calibration','runtime_budget.json');fid=fopen(out,'w');fprintf(fid,'%s\n',jsonencode(r,PrettyPrint=true));fclose(fid);
fprintf('RUNTIME_CALIBRATED root%.6f report%.6f dispatch%.6f rootMax%.6f reportMax%.6f\n',assumed,reportDelay,dispatchDelay,max(warm),max(report(6:end)));
end
