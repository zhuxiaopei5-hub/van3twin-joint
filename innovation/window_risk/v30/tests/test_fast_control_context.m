function groups=test_fast_control_context(e)
c=e.cfg;st=struct('retentionHealthy',false);[a,b,fast]=innovation_planning_context(st,c);
assert(a.innovation.onlyImmediateQueries);
assert(a.innovation.strictCandidateCount==1);
assert(fast && b==c.innovation.reportDecisionDelay && a.innovation.horizon==c.innovation.horizon && a.innovation.maxCandidates==c.innovation.maxCandidates);
assert(a.innovation.probeBudgetFraction==.001 && a.innovation.qualityCapacityFraction==.8 && a.innovation.terminalSeconds==c.innovation.terminalSeconds);
groups=1;st.retentionHealthy=true;[a,b,fast]=innovation_planning_context(st,c);
assert(~fast && isequal(a,c) && b==c.innovation.computeDelay);groups=groups+1;
c.innovation.fastRecovery=false;st.retentionHealthy=false;[a,b,fast]=innovation_planning_context(st,c);
assert(~fast && isequal(a,c) && b==c.innovation.computeDelay);groups=groups+1;
end
