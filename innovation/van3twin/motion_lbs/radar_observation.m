function [z,R] = radar_observation(geo,l,i,g,cfg)
%RADAR_OBSERVATION Generate the observation available at this sample time.
p=geo.pos(:,i,l); v=geo.vel(:,i,l);
rel=[p-g(1:2)';cfg.hUE-g(3)]; d=norm(rel);
z0=[atan2(rel(2),rel(1));asin(rel(3)/d);d;-v'*rel(1:2)/d];
scale=min(max((d/cfg.meas.dRef)^4,1),cfg.meas.maxScale);
sd=sqrt(scale)*[cfg.meas.sigTheta;cfg.meas.sigPhi;cfg.meas.sigD;cfg.meas.sigV];
z=z0+sd.*geo.measNoise(:,i,l);
reportedScale=1;
if isfield(geo,'reportedNoiseScale'), reportedScale=geo.reportedNoiseScale; end
R=diag((sd*reportedScale).^2);
end
