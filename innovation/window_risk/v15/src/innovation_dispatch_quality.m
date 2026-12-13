function decision=innovation_dispatch_quality(t,s,target,snr,acquired,m,G,cfg,p,bank)
% Public reports only. Expired quality never licenses a new switch.
c=cfg.innovation;decision=struct('status','request','reason','unconfirmed','currentSuccess',NaN,'targetSuccess',NaN);
currentFresh=t-acquired(s)<=c.servingMaxAge && isfinite(snr(s));
targetFresh=t-acquired(target)<=c.probeMaxAge && isfinite(snr(target));
if currentFresh,decision.currentSuccess=point(snr(s),p,bank);end
if ~targetFresh,return;end
decision.targetSuccess=point(snr(target),p,bank);
if ~currentFresh,decision.status='reject';decision.reason='serving-report-expired';return;end
current=decision.currentSuccess;next=decision.targetSuccess;healthy=current>=c.qualityCapacityFraction;
if healthy
 if next<c.qualityCapacityFraction,decision.status='reject';decision.reason='confirmed-poor-target';return;end
 if cfg.innovation.robustMotion
  if ~m.ready,decision.status='reject';decision.reason='motion-reacquisition';return;end
  direction=G(target,1:2)-G(s,1:2);direction=direction/max(eps,norm(direction));
  forward=direction*m.velocity+c.confidenceZ*m.velocityStd;
  if forward<0,decision.status='reject';decision.reason='behind-confident-motion';return;end
 end
elseif (1-min(1,c.handoverInterruptionPrior/c.qualityWindow))*next<=current+1e-10
 decision.status='reject';decision.reason='no-short-term-net-quality';return;
end
decision.status='allow';decision.reason='confirmed-usable-or-improving';
end
function y=point(x,p,bank)
phy=bank(p.cdmGroups,3);x=min(max(x,phy.snr_dB(1)),phy.snr_dB(end));
y=1-interp1(phy.snr_dB,phy.bler,x,'linear');
end
