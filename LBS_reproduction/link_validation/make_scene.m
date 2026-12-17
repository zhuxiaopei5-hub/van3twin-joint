function geo = make_scene(sc, rt, cfg, r, seed)
%PRECOMPUTE_ROUTE_OSM  Build route realisation using 35 GHz 3D SBR+diffraction
%   rays traced on the real Shenzhen Bao'an OpenStreetMap buildings (rt).
rng(seed);
traj = route_trajectory(sc.routes{r}, cfg, cfg.imm.turnRadius);
Ni = cfg.nMeasPerBlock; dT = cfg.dT;
nb = floor(traj.T / dT);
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

p1All = squeeze(geo.pos(:,1,:));           % 2 x nb
nG    = sc.nG;
NT    = prod(cfg.NgNB); MR = prod(cfg.NUE);
P_lin = 10^((cfg.Ptx_dBm - 30)/10);
B_Hz  = cfg.NRB * 12 * cfg.scs;
N0_W  = 10^((-174 + 10*log10(B_Hz) + cfg.NF_dB - 30)/10);
scaleSNR = sqrt(P_lin * NT * MR / N0_W);
N0_dBm   = 10*log10(N0_W) + 30;
lambda   = 3e8 / cfg.fc;
fG       = cfg.fc / 1e9;
v_ue     = upa_steering(0, 0, cfg.NUE);

% Nearest ray-traced point index for each 20 ms block
pIdx = zeros(1, nb);
for l = 1:nb
    [~, pIdx(l)] = min(hypot(rt.pts(:,1)-p1All(1,l), rt.pts(:,2)-p1All(2,l)));
end

% Residual clutter / foliage / vehicle shadowing (spatially correlated)
rho = exp(-cfg.speed*dT / cfg.shadowDcorr);
u = zeros(nG, nb); u(:,1) = randn(nG,1);
for l = 2:nb, u(:,l) = rho*u(:,l-1) + sqrt(1-rho^2)*randn(nG,1); end

geo.los = false(nG, nb);
for l = 1:nb
    for g = 1:nG
        geo.los(g,l) = rt.links(g, pIdx(l)).los;
    end
end
clutterSig = 2.0*geo.los + 4.5*(~geo.los);
geo.shadow = clutterSig .* u;
geo.rsrpNoise = 1.2 * randn(nG, nb);

% Per-seed random phase offset for diffuse/reflected paths
randPh = 2*pi*rand(nG, 8, nb);
diffAz = deg2rad(20)*randn(nG, 2);
diffEl = deg2rad(5)*randn(nG, 2);

h_snr   = complex(zeros(NT, nG, nb, 'single'));
snr_cb  = zeros(nG, nb);
rsrp_cb = zeros(nG, nb);

geo.cacheIndex=pIdx; geo.coh=complex(zeros(8,nG,nb)); geo.cohH=h_snr;
geo.rx=complex(zeros(8,nG,nb));geo.txaz=zeros(8,nG,nb);geo.txel=geo.txaz;geo.raz=geo.txaz;geo.rel=geo.txaz;
for g = 1:nG
    gv  = sc.gNB(g,:).';
    psi = sc.gNBpsi(g);
    hg  = complex(zeros(NT, nb));hc=hg;
    for l = 1:nb
        lk  = rt.links(g, pIdx(l));
        ue3 = [p1All(:,l); cfg.hUE];
        rel = ue3 - gv;
        d3  = max(norm(rel), 4);
        az0 = angle(exp(1j*(atan2(rel(2), rel(1)) - psi)));
        el0 = asin(max(-1, min(1, rel(3)/d3)));
        sh_lin = 10^(-geo.shadow(g,l)/20);

        if lk.nRays > 0
            K = min(lk.nRays, 8);
            az_k = angle(exp(1j*(lk.aod(1,1:K) - psi)));
            el_k = max(-pi/2+0.02, min(pi/2-0.02, lk.aod(2,1:K)));
            backEx = max(0, abs(az_k) - deg2rad(98));
            elem_dB = -min(20*(backEx / deg2rad(25)).^2, 18);

            % Exact Doppler/displacement phase shift from cached point to p1All(:,l)
            dp = p1All(:,l) - rt.pts(pIdx(l),:).';
            uArr = [cos(lk.aoa(2,1:K)).*cos(lk.aoa(1,1:K)); ...
                    cos(lk.aoa(2,1:K)).*sin(lk.aoa(1,1:K))];
            dPhase = (2*pi/lambda) * (dp.' * uArr);
            % Keep LoS phase coherent, perturb NLoS reflection phases across seeds
            nlosPh = reshape(randPh(g,1:K,l), 1, K);
            if lk.los, nlosPh(1) = 0; end
            totPh = lk.ph(1:K) + dPhase + nlosPh;

            amp = sh_lin * sqrt(10.^((-lk.pl_dB(1:K) + elem_dB)/10)) .* exp(1j*totPh);
            geo.rx(1:K,g,l)=scaleSNR*amp(:);
            geo.txaz(1:K,g,l)=az_k(:);geo.txel(1:K,g,l)=el_k(:);
            geo.raz(1:K,g,l)=lk.aoa(1,1:K);geo.rel(1:K,g,l)=lk.aoa(2,1:K);
            dAz_ue = angle(exp(1j*(lk.aoa(1,1:K) - lk.aoa(1,1))));
            dEl_ue = lk.aoa(2,1:K) - lk.aoa(2,1);
            rxG = (v_ue' * upa_steering(dAz_ue, dEl_ue, cfg.NUE));     % 1 x K
            A_tx = upa_steering(az_k, el_k, cfg.NgNB);                 % 16 x K
            hg(:,l) = scaleSNR * (conj(A_tx) * (amp .* rxG).');
            % phase is positive path delay; +dp.uArr shortens the path.
            ac=abs(amp).*exp(1j*(-lk.ph(1:K)+(2*pi*cfg.fc/299792458)*(dp.'*uArr)));
            geo.coh(1:K,g,l)=scaleSNR*ac(:);
            hc(:,l)=scaleSNR*(conj(A_tx)*(ac.*rxG).');
        else
            error('missing ray in audited cache')
            % Deep urban shadow (>2 reflections / >1 diffraction blocked):
            % weak diffuse street-canyon scatterfloor (38.901 UMi-NLoS + 10 dB blockage)
            PL_deep = 32.4 + 35.3*log10(d3) + 21.3*log10(fG) + geo.shadow(g,l);
            az_d = [az0 + diffAz(g,1), az0 + diffAz(g,2)];
            el_d = max(-pi/2+0.02, min(pi/2-0.02, [el0 + diffEl(g,1), el0 + diffEl(g,2)]));
            amp  = sqrt(0.5 * 10^(-PL_deep/10)) * exp(1j*reshape(randPh(g,1:2,l),1,2));
            A_tx = upa_steering(az_d, el_d, cfg.NgNB);
            hg(:,l) = scaleSNR * (conj(A_tx) * amp.');
        end
    end
    h_snr(:, g, :) = single(hg);geo.cohH(:,g,:)=single(hc);
    cbLin = max(abs(sc.codebookVecs.' * hg).^2, [], 1);
    snr_cb(g,:)  = 10*log10(max(cbLin, 1e-10));
    rsrp_cb(g,:) = snr_cb(g,:) + N0_dBm;
end

geo.h_snr   = h_snr;
geo.snr_cb  = snr_cb;
geo.rsrp_cb = rsrp_cb;
geo.measNoise = randn(4, Ni, nb);
geo.TintComm = zeros(1,64); geo.TintIsac = zeros(1,64);
for k = 1:64
    geo.TintComm(k) = interruption_model('comm', cfg);
    geo.TintIsac(k) = interruption_model('isac', cfg);
end
end
