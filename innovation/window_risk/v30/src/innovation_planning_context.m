function [local,budget,fast]=innovation_planning_context(st,cfg)
% A confirmed QoS deficit uses the already-declared report control horizon.
% Actual execution must fit that existing CPU budget, or the action is lost.
local=cfg;fast=cfg.innovation.fastRecovery && isfield(st,'retentionHealthy') && ~st.retentionHealthy;
if fast
 local.innovation.computeDelay=cfg.innovation.reportDecisionDelay;
 if cfg.innovation.scopeConsistent
  local.innovation.horizon=cfg.innovation.horizon;local.innovation.strictCandidateCount=1;
  if ~cfg.innovation.preserveCandidatePool,local.innovation.maxCandidates=1;end
 else,local.innovation.horizon=cfg.innovation.reportHorizon;end
 local.innovation.onlyImmediateQueries=true;
end
budget=local.innovation.computeDelay;
end
