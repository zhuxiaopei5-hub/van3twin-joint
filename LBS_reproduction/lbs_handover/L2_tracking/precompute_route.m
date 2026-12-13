function geo = precompute_route(sc, cfg, r, seed)
%PRECOMPUTE_ROUTE  Ground truth + common random numbers + vectorised MIMO
%   channels for one route run (shared across all HO algorithms & TTT/CTT).
rng(seed);
traj = route_trajectory(sc.routes{r}, cfg, cfg.imm.turnRadius);
Ni = cfg.nMeasPerBlock; dT = cfg.dT;
nb = floor(traj.T/dT);
tMeas = cfg.measOffsets;
assert(numel(tMeas)==Ni && tMeas(1)==0 && all(diff(tMeas)>0) && tMeas(end)<dT, ...
    'Invalid radar observation timestamps');

geo.measOffsets = tMeas;
geo.r = r; geo.nb = nb; geo.T = nb*dT; geo.Ni = Ni;
geo.pos = zeros(2,Ni,nb); geo.vel = zeros(2,Ni,nb); geo.hd = zeros(1,nb);
for l = 1:nb
    for i = 1:Ni
        [p, v, h] = traj.eval((l-1)*dT + tMeas(i));
        geo.pos(:,i,l) = p; geo.vel(:,i,l) = v;
        if i == 1, geo.hd(l) = h; end
    end
end

nG = sc.nG;
geo.los = false(nG, nb);
p1All = squeeze(geo.pos(:,1,:));           % 2 x nb
for l = 1:nb
    for g = 1:nG
        geo.los(g,l) = los2d(sc.gNB(g,1:2), p1All(:,l), sc.buildings);
    end
end
rho = exp(-cfg.speed*dT/cfg.shadowDcorr);
u = zeros(nG, nb); u(:,1) = randn(nG,1);
for l = 2:nb, u(:,l) = rho*u(:,l-1) + sqrt(1-rho^2)*randn(nG,1); end
sig = cfg.shadowStd(1)*geo.los + cfg.shadowStd(2)*(~geo.los);
geo.shadow = sig.*u;
geo.rsrpNoise = 1.2*randn(nG, nb);

% Multipath scatterers & vectorised pre-beamformer channel h_snr (16 x nG x nb)
dAz0 = deg2rad(18)*randn(nG, 3);
dEl0 = deg2rad(6)*randn(nG, 3);
ph0  = 2*pi*rand(nG, 4, nb);
geo.scat_dAz = dAz0; geo.scat_dEl = dEl0; geo.scat_ph = ph0;

fG    = cfg.fc/1e9;
NT    = prod(cfg.NgNB); MR = prod(cfg.NUE);
P_lin = 10^((cfg.Ptx_dBm - 30)/10);
B_Hz  = cfg.NRB * 12 * cfg.scs;
N0_W  = 10^((-174 + 10*log10(B_Hz) + cfg.NF_dB - 30)/10);
scaleSNR = sqrt(P_lin * NT * MR / N0_W);
N0_dBm   = 10*log10(N0_W) + 30;

v_ue = upa_steering(0, 0, cfg.NUE);        % 4 x 1
Klin = 10^(12/10);
pwrLos  = [Klin/(Klin+1); (1/(Klin+1))/3 * ones(3,1)];
pwrNlos = [0.10; 0.30; 0.30; 0.30];

h_snr   = complex(zeros(NT, nG, nb, 'single'));
snr_cb  = zeros(nG, nb);
rsrp_cb = zeros(nG, nb);

A_rx_g_cache = cell(nG,1); %#ok<NASGU>
for g = 1:nG
    gv  = sc.gNB(g,:).';
    psi = sc.gNBpsi(g);
    rel = [p1All; repmat(cfg.hUE,1,nb)] - gv;          % 3 x nb
    d3  = max(sqrt(sum(rel.^2, 1)), 4);                % 1 x nb
    az0 = angle(exp(1j*(atan2(rel(2,:), rel(1,:)) - psi)));
    el0 = asin(max(-1, min(1, rel(3,:)./d3)));

    PL_los  = 32.4 + 21.0*log10(d3) + 20.0*log10(fG);
    PL_nlos = max(PL_los, 22.4 + 35.3*log10(d3) + 21.3*log10(fG) - 0.3*(cfg.hUE - 1.5));
    losMask = geo.los(g,:);
    PL_eff  = PL_los.*losMask + PL_nlos.*(~losMask) + geo.shadow(g,:); % 1 x nb

    % 4 x nb angles across all blocks simultaneously
    az_k = [az0; az0 + dAz0(g,:).'];                   % 4 x nb
    el_k = max(-pi/2+0.02, min(pi/2-0.02, [el0; el0 + dEl0(g,:).']));
    backEx = max(0, abs(az_k) - deg2rad(98));
    elem_dB = -min(20*(backEx / deg2rad(25)).^2, 18);  % 4 x nb

    pwrMat = pwrLos * losMask + pwrNlos * (~losMask);  % 4 x nb
    phMat  = reshape(ph0(g,:,:), 4, nb);
    alpha  = sqrt(10.^((-PL_eff + elem_dB)/10) .* pwrMat) .* exp(1j*phMat); % 4 x nb

    % UE receive factor: depends only on scatterer offsets (az_k - az0, el_k - el0)
    dAz_ue = [0, dAz0(g,:)]; dEl_ue = [0, dEl0(g,:)];
    rxGain = (v_ue' * upa_steering(dAz_ue, dEl_ue, cfg.NUE)).';        % 4 x 1

    A_all = upa_steering(az_k(:).', el_k(:).', cfg.NgNB);              % 16 x (4*nb)
    A_all = reshape(conj(A_all), NT, 4, nb);                           % conj(a_k)
    w_all = reshape(alpha .* rxGain, 1, 4, nb);
    hg    = scaleSNR * squeeze(sum(A_all .* w_all, 2));                % 16 x nb
    h_snr(:, g, :) = single(hg);

    % 8-beam codebook sweep across all nb blocks at once
    cbLin = max(abs(sc.codebookVecs.' * hg).^2, [], 1);                % 1 x nb
    snr_cb(g,:)  = 10*log10(max(cbLin, 1e-10));
    rsrp_cb(g,:) = snr_cb(g,:) + N0_dBm;
end
geo.h_snr   = h_snr;
geo.snr_cb  = snr_cb;
geo.rsrp_cb = rsrp_cb;

% Radar measurement unit noise and pre-sampled interruption durations
geo.measNoise = randn(4, Ni, nb);
geo.TintComm = zeros(1,64); geo.TintIsac = zeros(1,64);
for k = 1:64
    geo.TintComm(k) = interruption_model('comm', cfg);
    geo.TintIsac(k) = interruption_model('isac', cfg);
end
end
