function groups=test_protection_horizon(e)
c=e.cfg;k=c.innovation;
latestProtected=k.reportDecisionDelay+k.dispatchDecisionDelay+c.T_prepISAC+k.handoverInterruptionPrior+k.returnHoldDown;
assert(k.reportHorizon>=latestProtected-1e-10 && k.reportHorizon<latestProtected+c.dT+1e-10);groups=1;
requestSpan=k.computeDelay+k.probeDuration+k.probeDelay+2*c.dT+k.reportHorizon;
assert(k.horizon>=requestSpan-1e-10);groups=groups+1;
st=struct('retentionHealthy',false);[a,b,fast]=innovation_planning_context(st,c);
assert(fast && b==k.reportDecisionDelay && a.innovation.horizon>=latestProtected && a.innovation.worlds==k.worlds);
assert(a.innovation.probeBudgetFraction==.001 && a.innovation.confidenceZ==k.confidenceZ);groups=groups+1;
end
