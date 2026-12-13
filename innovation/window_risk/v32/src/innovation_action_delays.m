function delays=innovation_action_delays(st,cfg,earliest)
% Add calendar opportunities while the source is healthy; no future reports.
delays=earliest;c=cfg.innovation;
if ~c.windowRiskPlanning || (isfield(st,'retentionHealthy') && ~st.retentionHealthy),return;end
% Split a predicted interruption across adjacent global service windows.
dispatch=double(c.modelDispatchTiming)*c.dispatchDecisionDelay;
W=c.qualityWindow;middle=st.time+earliest+dispatch+cfg.T_prepISAC+c.handoverInterruptionPrior/2;
boundary=ceil((middle-1e-10)/W)*W;
split=boundary-st.time-dispatch-cfg.T_prepISAC-c.handoverInterruptionPrior/2;
% An interruption starting at DRX Off can preserve the next complete packet.
command=st.time+earliest+dispatch+cfg.T_prepISAC;off=floor(command/.010)*.010+.005;
if off<command-1e-10,off=off+.010;end
drx=off-st.time-dispatch-cfg.T_prepISAC;
new=[split drx];new=new(new>earliest+1e-10 & new<=earliest+W+1e-10 & new<c.horizon);
delays=unique([earliest new]);
end
