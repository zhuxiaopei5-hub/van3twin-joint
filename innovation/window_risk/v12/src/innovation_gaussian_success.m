function probability=innovation_gaussian_success(mu,sigma,phy)
% Exact Gaussian expectation of the clamped piecewise-linear PHY LUT.
shape=size(mu);x=mu(:);knots=phy.snr_dB(:).';f=1-phy.bler(:);
if sigma==0
 probability=reshape(interp1(phy.snr_dB,f,min(max(x,knots(1)),knots(end)),'linear'),shape);return;
end
slope=diff(f)./diff(phy.snr_dB(:));change=[slope(1);diff(slope);-slope(end)];
d=x-knots;z=d/sigma;positive=d.*(.5*erfc(-z/sqrt(2)))+sigma*exp(-.5*z.^2)/sqrt(2*pi);
probability=reshape(max(0,min(1,f(1)+positive*change)),shape);
end
