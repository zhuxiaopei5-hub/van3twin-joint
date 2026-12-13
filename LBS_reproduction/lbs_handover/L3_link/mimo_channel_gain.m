function [snr_dB, rsrp_dBm, bestBeam] = mimo_channel_gain(cfg, sc, gIdx, ue3, los, shadow_dB, f_gNB, scat)
%MIMO_CHANNEL_GAIN  Post-beamforming SNR and RSRP per paper Eq. (1), (3), (4).
%   Models 1 LoS path (when los=true) + (K-1)=3 NLoS scatterer paths with
%   4x4 gNB UPA steering a(theta,phi) and 2x2 UE UPA steering u(theta,phi).
%
%   Note: With steering vector a(theta) in Eq. (3), matched-filter beamforming
%   uses Hermitian inner product a^H(theta)*f so |a^H(theta)*a(theta)| = 1.

g   = sc.gNB(gIdx,:);
psi = sc.gNBpsi(gIdx);
rel = ue3(:) - g(:);
d3  = max(norm(rel), 4);
az0 = angle(exp(1j*(atan2(rel(2), rel(1)) - psi)));   % local azimuth wrt panel
el0 = asin(max(-1, min(1, rel(3)/d3)));

% Path loss (3GPP TR 38.901 UMi-Street Canyon, fc = 35 GHz)
fG = cfg.fc/1e9;
PL_los  = 32.4 + 21.0*log10(d3) + 20.0*log10(fG);
PL_nlos = max(PL_los, 22.4 + 35.3*log10(d3) + 21.3*log10(fG) - 0.3*(cfg.hUE - 1.5));

% K = 4 paths: k=1 direct/diffracted, k=2..4 street-canyon scatterers
az_k = [az0, az0 + scat.dAz];
el_k = max(-pi/2+0.02, min(pi/2-0.02, [el0, el0 + scat.dEl]));

if los
    % Ricean K-factor = 12 dB in LoS street canyon
    PL_eff = PL_los + shadow_dB;
    Klin = 10^(12/10);
    pwr = [Klin/(Klin+1), (1/(Klin+1))/3 * ones(1,3)];
else
    % Blocked by building: NLoS scatterers dominate
    PL_eff = PL_nlos + shadow_dB;
    pwr = [0.10, 0.30, 0.30, 0.30];
end

% Back-baffle attenuation only behind building wall (|az_local| > 98 deg)
backExcess = max(0, abs(az_k) - deg2rad(98));
elemGain_dB = -min(20*(backExcess / deg2rad(25)).^2, 18);
alpha = sqrt(10.^((-PL_eff + elemGain_dB)/10) .* pwr) .* exp(1j*scat.phase);  % 1x4

% gNB 4x4 UPA and UE 2x2 UPA steering vectors, Eq. (3)
A_tx = upa_steering(az_k, el_k, cfg.NgNB);     % 16 x 4
A_rx = upa_steering(az_k - az0, el_k - el0, cfg.NUE);
v_ue = upa_steering(0, 0, cfg.NUE);
rxGain = (v_ue' * A_rx);                       % 1 x 4 (Hermitian inner product)

NT = prod(cfg.NgNB); MR = prod(cfg.NUE);
P_lin = 10^((cfg.Ptx_dBm - 30)/10);
B_Hz  = cfg.NRB * 12 * cfg.scs;
N0_W  = 10^((-174 + 10*log10(B_Hz) + cfg.NF_dB - 30)/10);

% Effective channel row vector (1 x 16): sum_k alpha_k * rxGain_k * a_k^H
h_vec = (alpha .* rxGain) * (A_tx');

if isempty(f_gNB)
    % Sweep 8-beam codebook (comm-only SSB measurement)
    gains = abs(h_vec * sc.codebookVecs).^2;   % 1 x 8
    [g2, bestBeam] = max(gains);
else
    bestBeam = 0;
    g2 = abs(h_vec * f_gNB(:))^2;
end

Prx_W    = P_lin * NT * MR * g2;
rsrp_dBm = 10*log10(max(Prx_W, 1e-20)) + 30;
snr_dB   = 10*log10(max(Prx_W / N0_W, 1e-10));
end
