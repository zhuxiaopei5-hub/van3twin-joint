function innovation_warmup(e)
% Compile a public, known-model fixture before trials. No route data used.
cfg=e.cfg;sc=build_scenario(cfg);
st=struct('time',5,'serving',1,'position',[-4;0],'velocity',[12;0], ...
 'dtc',zeros(sc.nG,1),'K',16,'G',sc.gNB,'psi',sc.gNBpsi,'distanceCandidate',2, ...
 'spentProbeBits',0,'pendingProbe',false,'lastProbe',-inf(sc.nG,1));st.dtc(2)=8;
b=predict_link_belief('init',sc.nG,cfg);
for k=1:3,plan_information_handover(st,b,cfg,e.profile,e.bank);end
cache=innovation_report_fixture(cfg,e.profile,e.bank);
for k=1:12
 innovation_report_choice(cache,8,13,cfg);
 innovation_report_choice(cache,30,-20,cfg);
 innovation_report_choice(cache,-10,25,cfg);
end
end
