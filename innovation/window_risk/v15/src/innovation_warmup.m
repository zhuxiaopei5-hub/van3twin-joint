function innovation_warmup(e)
% Compile a public, known-model fixture before trials. No route data used.
cfg=e.cfg;sc=build_scenario(cfg);
st=struct('time',5,'serving',1,'position',[-4;0],'velocity',[12;0], ...
 'dtc',zeros(sc.nG,1),'K',16,'G',sc.gNB,'psi',sc.gNBpsi,'distanceCandidate',2, ...
 'spentProbeBits',0,'pendingProbe',false,'lastProbe',-inf(sc.nG,1));st.dtc(2)=8;
m=innovation_motion('init');m.ready=true;m.position=st.position;m.velocity=st.velocity;m.time=st.time;
st=innovation_public_state(st.time,st.serving,st.position,m,st.dtc,2,st.G,st.psi,0,false,st.lastProbe,-inf(sc.nG,1),true,cfg);
st.pastGaps=zeros(0,2);st.vetoUntil(3)=st.time+.2;
b=predict_link_belief('init',sc.nG,cfg);
for k=1:3,plan=plan_information_handover(st,b,cfg,e.profile,e.bank);end %#ok<NASGU>
cache=innovation_report_fixture(cfg,e.profile,e.bank);
for k=1:12
 [chosen,diagnostic]=innovation_report_choice(cache,8,13,cfg); %#ok<ASGLU>
 [chosen,diagnostic]=innovation_report_choice(cache,30,-20,cfg); %#ok<ASGLU>
 [chosen,diagnostic]=innovation_report_choice(cache,-10,25,cfg); %#ok<ASGLU>
end
st.positionStd=1;st.velocityStd=2;st.turnRate=0;st.turnRateStd=.35;st.controlHold=cfg.innovation.reportDecisionDelay;
b.variance(1)=1;b.variance(2)=cfg.innovation.probeNoiseStd^2+cfg.innovation.fadingPriorStd^2;
b.time(1:2)=st.time-.02;b.delivery(1:2)=st.time-.005;b.position(:,1:2)=repmat(st.position,1,2);
st.retentionHealthy=false;
for k=1:4,plan=replan_information_report(st,b,cfg,e.profile,e.bank,-10,25,2);end %#ok<NASGU>
m=innovation_motion('init');m.ready=true;m.velocity=[12;0];m.time=1;m.positionStd=.2;m.velocityStd=.1;
b=predict_link_belief('init',sc.nG,cfg);b.time(2)=.8;b.delivery(2)=.805;b.position(:,2)=m.position;b.variance(2)=1;b.mean(2)=25-innovation_nominal_snr(m.position,sc.gNB(2,:),sc.gNBpsi(2),cfg);
for k=1:12
 quality=innovation_dispatch_quality(1,1,2,[20;mod(k,3)*10],[.99;.99],m,sc.gNB(1:2,:),cfg,e.profile,e.bank); %#ok<NASGU>
end
for k=1:6,certificate=innovation_link_certificate(1,1,2,m,b,sc.gNB,sc.gNBpsi,cfg,e.profile,e.bank);end %#ok<NASGU>
for k=1:8,headroom=innovation_quality_headroom(b,2,.81,sc.gNB,sc.gNBpsi,cfg,e.profile,e.bank);end %#ok<NASGU>

end
