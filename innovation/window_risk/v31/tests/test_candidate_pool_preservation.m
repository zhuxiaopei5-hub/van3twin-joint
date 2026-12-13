function groups=test_candidate_pool_preservation(e)
c=e.cfg;G=[-20 0 8;18 0 8;23 0 8];psi=[0;pi;pi];
st=struct('time',5,'serving',1,'position',[0;0],'velocity',[10;0], ...
 'dtc',[0;0;0],'K',16,'G',G,'psi',psi,'distanceCandidate',2, ...
 'spentProbeBits',0,'pendingProbe',true,'lastProbe',-inf(3,1), ...
 'vetoUntil',-inf(3,1),'returnProtectionUntil',-inf(3,1),'retentionHealthy',false,'motionReady',true);
b=predict_link_belief('init',3,c);b.time(:)=4.99;b.delivery(:)=4.995;
b.position(:)=0;b.variance(:)=1;b.fastVariance(:)=1;b.lastSNR=[-20;-25;25];
for g=1:3,b.mean(g)=b.lastSNR(g)-innovation_nominal_snr(st.position,G(g,:),psi(g),c);end
[local,budget,fast]=innovation_planning_context(st,c);
assert(fast && budget==c.innovation.reportDecisionDelay && local.innovation.strictCandidateCount==1);
fixed=plan_information_handover(st,b,local,e.profile,e.bank);
% The nearest future site is observed poor; an already-confirmed good
% alternative remains available and requires no extra paid measurement.
assert(strcmp(fixed.kind,'switch') && fixed.target==3 && fixed.candidateCount==1);groups=1;
bug=local;bug.innovation.maxCandidates=1;
previous=plan_information_handover(st,b,bug,e.profile,e.bank);
assert(~strcmp(previous.kind,'switch') || previous.target~=3);groups=groups+1;
end
