function mu=innovation_nominal_snr(position,G,psi,cfg)
% Public site pose and propagation prior only: no map, LOS or channel array.
delta=[position(:);cfg.hUE].'-G;d=max(4,sqrt(sum(delta.^2,2)));
az=atan2(delta(:,2),delta(:,1))-psi;az=atan2(sin(az),cos(az));
panel=min(20*(max(0,abs(az)-deg2rad(98))/deg2rad(25)).^2,18);
noise=-174+10*log10(cfg.NRB*12*cfg.scs)+cfg.NF_dB;
mu=cfg.Ptx_dBm+10*log10(prod(cfg.NgNB)*prod(cfg.NUE))-noise- ...
 (32.4+21*log10(d)+20*log10(cfg.fc/1e9))-panel;
end
