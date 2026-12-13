function plan=replan_information_report(st,belief,cfg,p,bank,varargin)
% Rebuild posterior link worlds from delivered reports and the live state.
% Root EVSI is an approximate request score; this receding-horizon check
% can reject or replace its anticipated action. Both latencies are charged.
local=cfg;local.innovation.computeDelay=cfg.innovation.reportDecisionDelay;
local.innovation.horizon=cfg.innovation.reportHorizon;st.controlHold=cfg.innovation.reportDecisionDelay;
local.innovation.enableQueries=false;local.innovation.timingDelays=0;plan=plan_information_handover(st,belief,local,p,bank);
plan.recoveryApplied=false;plan.recoveryGainLowerBits=0;plan.recoverySourceUpper=NaN;plan.recoveryTargetLower=NaN;
if numel(varargin)==3
 rec=innovation_report_recovery(st,belief,varargin{1},varargin{2},varargin{3},cfg,p,bank);
 plan.recoveryGainLowerBits=rec.gainLowerBits;plan.recoverySourceUpper=rec.sourceUpper;plan.recoveryTargetLower=rec.targetLower;
 if strcmp(plan.kind,'baseline') && rec.allowed
  plan.kind='switch';plan.target=varargin{3};plan.reason='confirmed-poor-source-recovery';
  plan.validUntil=st.time+cfg.innovation.qualityWindow;plan.recoveryApplied=true;
 end
end
plan.reason=['fresh-report-' plan.reason];
end
