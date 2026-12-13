function [snr, rsrp] = link_budget(cfg, g, ue3, los, shadow_dB, beamLoss_dB)
%LINK_BUDGET  SNR (dB) and RSRP-like power (dBm) from gNB g(1x3) to UE ue3(3x1).
%   Path loss: 3GPP TR 38.901 UMi-Street Canyon (LOS / NLOS).
d3 = norm(g(:) - ue3(:)); d3 = max(d3, 5);
fG = cfg.fc/1e9;
PL_los = 32.4 + 21*log10(d3) + 20*log10(fG);
if los
    PL = PL_los;
else
    PL_nlos = 22.4 + 35.3*log10(d3) + 21.3*log10(fG) - 0.3*(cfg.hUE - 1.5);
    PL = max(PL_los, PL_nlos);
end
Gt = 10*log10(prod(cfg.NgNB));
Gr = 10*log10(prod(cfg.NUE));
B  = cfg.NRB*12*cfg.scs;
N  = -174 + 10*log10(B) + cfg.NF_dB;
rsrp = cfg.Ptx_dBm + Gt + Gr - PL - shadow_dB - beamLoss_dB;
snr  = rsrp - N;
end
