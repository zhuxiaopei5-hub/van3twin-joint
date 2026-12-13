function certificate=innovation_link_certificate(t,s,target,m,belief,G,psi,cfg,p,bank)
% Reuse an observed level only while its predicted lower quality is usable.
% This licenses ordinary DIST continuation, never an unconfirmed active move.
assert(all(belief.delivery<=t+1e-10),'lbs:FutureCertificate','Undelivered quality in certificate');
c=cfg.innovation;certificate=struct('allowed',false,'lowerSuccess',NaN,'age',t-belief.time(target));
maximumAge=c.reportHorizon;
if c.separateCertificateAge,maximumAge=c.certificateMaxAge;end
if ~isfinite(belief.time(target)) || certificate.age>maximumAge || ~m.ready,return;end
direction=G(target,1:2)-G(s,1:2);direction=direction/max(eps,norm(direction));
if direction*m.velocity-c.confidenceZ*m.velocityStd<=0,return;end
st=struct('position',m.position+m.velocity*max(0,t-m.time),'velocity',m.velocity, ...
 'positionStd',m.positionStd,'velocityStd',m.velocityStd,'turnRate',m.turnRate,'turnRateStd',m.turnRateStd);
[positions,spread]=innovation_motion_path(st,c.dispatchDecisionDelay);
q=predict_link_belief('predict',belief,positions,t+c.dispatchDecisionDelay,G,psi,cfg);
distance=max(4,norm([positions;cfg.hUE]-G(target,:).'));gradient=21/log(10)/distance;
sigma=hypot(q.levelStd(target),gradient*spread);lower=q.mean(target)-c.confidenceZ*sigma;
certificate.lowerSuccess=innovation_gaussian_success(lower,q.fadingStd(target),bank(p.cdmGroups,3));
certificate.allowed=certificate.lowerSuccess>=c.qualityCapacityFraction;
end
