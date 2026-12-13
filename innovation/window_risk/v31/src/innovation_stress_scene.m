function out=innovation_stress_scene(geo,cfg,regime)
% Identical perturbation for every policy; no dependence on its chosen cell.
out=geo;
switch regime
 case 'nominal'
 case 'margin6'
  out.h_snr=geo.h_snr*single(10^(-6/20));
  % The reference clips linear codebook power at 1e-10 before taking dB.
  % Shift the physical channel and retain that same floor, including cells
  % already below the floor, instead of producing an inconsistent -106 dB.
  out.snr_cb=max(-100,geo.snr_cb-6);out.rsrp_cb=out.snr_cb+(geo.rsrp_cb-geo.snr_cb);
 case 'sensor_bias'
  x=reshape(geo.measNoise,4,[]);rho=.8;u=x;
  for j=2:size(x,2),u(:,j)=rho*u(:,j-1)+sqrt(1-rho^2)*x(:,j);end
  u(1,:)=u(1,:)+3;u(3,:)=u(3,:)+3;out.measNoise=reshape(u,size(geo.measNoise));
 otherwise,error('lbs:InnovationRegime','Unknown shared stress condition');
end
out.innovationRegime=regime;
assert(isequal(size(out.h_snr),size(geo.h_snr)) && out.T==geo.T);
end
