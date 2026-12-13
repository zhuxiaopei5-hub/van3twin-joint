function groups=test_report_recovery(e)
cfg=e.cfg;st=struct('time',2,'serving',1,'retentionHealthy',false);b=predict_link_belief('init',2,cfg);b.variance(:)=1;b.variance(2)=cfg.innovation.probeNoiseStd^2+cfg.innovation.fadingPriorStd^2;b.time(:)=1.99;b.delivery(:)=2;
a=innovation_report_recovery(st,b,-10,25,2,cfg,e.profile,e.bank);assert(a.allowed && a.gainLowerBits>0);groups=1;
a=innovation_report_recovery(st,b,-10,0,2,cfg,e.profile,e.bank);assert(~a.allowed);groups=groups+1;
st.retentionHealthy=true;a=innovation_report_recovery(st,b,-10,25,2,cfg,e.profile,e.bank);assert(~a.allowed);groups=groups+1;
st.retentionHealthy=false;b.time(2)=1.5;a=innovation_report_recovery(st,b,-10,25,2,cfg,e.profile,e.bank);assert(~a.allowed);groups=groups+1;
b.time(2)=1.99;cfg.innovation.qualityRecovery=false;a=innovation_report_recovery(st,b,-10,25,2,cfg,e.profile,e.bank);assert(~a.allowed);groups=groups+1;
% A recovery query pays for the next predicted cell rather than assuming
% that an unobserved distance handover can execute without confirmation.
cfg=e.cfg;cfg.innovation.scopeConsistent=false;cfg.innovation.horizon=1.5;cfg.innovation.reportHorizon=.5;cfg.innovation.returnHoldDown=0;cfg.innovation.closedLoopValue=false;cfg.innovation.modelDispatchTiming=false;cfg.innovation.reportAcquisitionClock=false;
cfg.innovation.modelDispatchGate=false;cfg.innovation.reportProtectionTiming=false;
G=[-20 0 8;20 0 8];psi=[0;pi];st=struct('time',5,'serving',1,'position',[-1;0],'velocity',[10;0], ...
 'dtc',[0;0],'K',16,'G',G,'psi',psi,'distanceCandidate',2,'spentProbeBits',0,'pendingProbe',false, ...
 'lastProbe',[-inf;-inf],'retentionHealthy',false);
b=predict_link_belief('init',2,cfg);b.time(1)=4.99;b.delivery(1)=4.995;b.position(:,1)=st.position;
b.variance(1)=1;b.mean(1)=-10-innovation_nominal_snr(st.position,G(1,:),psi(1),cfg);
plan=plan_information_handover(st,b,cfg,e.profile,e.bank);
assert(strcmp(plan.kind,'probe') && plan.recoveryQuery && plan.target==2 && plan.recoveryQueryGainBits>0);groups=groups+1;
% Recovery admission must remain valid when further candidates are visited.
st.G=[G;0 20 8];st.psi=[psi;-pi/2];st.dtc=[0;0;0];st.lastProbe=-inf(3,1);
b3=predict_link_belief('init',3,cfg);b3.time(1)=4.99;b3.delivery(1)=4.995;b3.position(:,1)=st.position;
b3.variance(1)=1;b3.mean(1)=b.mean(1);
plan=plan_information_handover(st,b3,cfg,e.profile,e.bank);assert(strcmp(plan.kind,'probe') && plan.recoveryQuery && plan.target==2);groups=groups+1;
end
