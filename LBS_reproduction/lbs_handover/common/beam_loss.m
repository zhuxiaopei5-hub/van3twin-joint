function L = beam_loss(dAz, dEl, N)
%BEAM_LOSS  Pointing loss (dB) of an N(1)xN(2) half-wavelength UPA beam,
%   Gaussian main-lobe approximation, HPBW ~ 102/N deg, floor at 25 dB.
h1 = deg2rad(102/N(1)); h2 = deg2rad(102/N(2));
dAz = angle(exp(1j*dAz));
L = min(12*(dAz/h1).^2 + 12*(dEl/h2).^2, 25);
end
