function [snr,position]=innovation_world_snr(geo,sc,cfg,cell,t,kf,estPos,estTime)
% Simulator physics only. This function is never passed into the planner.
l=min(geo.nb,floor((t+1e-10)/cfg.dT)+1);position=estPos;
if isempty(estPos),snr=geo.snr_cb(cell,l);return;end
elapsed=max(0,t-estTime);
if ~isempty(kf)
 step=cfg;step.dT=elapsed;x=kf_polar('predict',kf,step);
 xyz=kf.origin+x(3)*[cos(x(2))*cos(x(1));cos(x(2))*sin(x(1));sin(x(2))];position=xyz(1:2);
end
rel=[position;cfg.hUE]-sc.gNB(cell,:)';az=atan2(rel(2),rel(1))-sc.gNBpsi(cell);
beam=upa_steering(atan2(sin(az),cos(az)),atan2(rel(3),norm(rel(1:2))),cfg.NgNB);
h=double(geo.h_snr(:,cell,l));snr=10*log10(max(abs(h.'*beam)^2,1e-10));
end
