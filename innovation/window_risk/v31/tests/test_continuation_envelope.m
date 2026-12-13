function groups=test_continuation_envelope(e)
% Public-only regression: retaining an already good link must not be valued
% as a new intervention solely because raw DIST predicts a bad target.
c=e.cfg;G=[-40 0 8;8 0 8;23 0 8];
st=struct('time',5,'serving',1,'position',[-30;0],'velocity',[20;0], ...
 'dtc',[0;0;0],'K',16,'G',G,'psi',[0;pi;pi],'distanceCandidate',2, ...
 'spentProbeBits',0,'pendingProbe',true,'lastProbe',-inf(3,1), ...
 'vetoUntil',-inf(3,1),'returnProtectionUntil',-inf(3,1), ...
 'retentionHealthy',true,'motionReady',true);
b=predict_link_belief('init',3,c);b.time(1:2)=4.99;b.delivery(1:2)=4.995;
b.position(:,1:2)=repmat(st.position,1,2);b.variance(1:2)=1;b.fastVariance(:)=1;
b.lastSNR=[25;-25;NaN];
for g=1:2
 b.mean(g)=b.lastSNR(g)-innovation_nominal_snr(st.position,G(g,:),st.psi(g),c);
end
[local,~,~]=innovation_planning_context(st,c);raw=local;raw.innovation.continuationEnvelope=false;
before=plan_information_handover(st,b,raw,e.profile,e.bank);
after=plan_information_handover(st,b,local,e.profile,e.bank);
assert(strcmp(before.kind,'defer') && before.predictedGainBits>100e6);
assert(strcmp(after.kind,'baseline') && after.gainLowerBits==0);
assert(after.continuationExpectedUtilityBits>=after.baselineUtilityBits);
assert(strcmp(after.continuationBenchmark,'conservative-raw-or-stay-envelope'));groups=1;
% Delivered feedback uses the same selector as before. The conservative
% bound only gates optional root admission and cannot alter report actuation.
local.innovation.enableQueries=false;raw.innovation.enableQueries=false;
a=plan_information_handover(st,b,local,e.profile,e.bank);
d=plan_information_handover(st,b,raw,e.profile,e.bank);
assert(isequaln(a,d));groups=groups+1;
end
