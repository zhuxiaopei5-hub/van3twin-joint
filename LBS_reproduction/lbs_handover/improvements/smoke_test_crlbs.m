%SMOKE_TEST_CRLBS  Quick paired check of baselines vs ablations vs CR-LBS.
clear;
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'), fullfile(root,'improvements'));

cfg = lbs_config();
sc  = build_scenario(cfg);
S   = load(fullfile(root,'results','L3_phy_lut.mat')); phy = S.phy;

schemes = {
    'DIST',    0, 'ISAC-Dist (Paper)'
    'DIST_RG', 0, 'Dist + ReadinessGate'
    'PROB',    0, 'ISAC-Prob (Paper)'
    'PROB_CS', 0, 'Prob + Conf/Speed'
    'CRLBS',   0, 'CR-LBS (Proposed)'
    };

fprintf('=== S1: Nominal Street Canyon (K = 0, 4, 16, 32) ===\n');
for K = [0 4 16 32]
    fprintf('--- CTT = %d ---\n', K);
    for a = 1:size(schemes,1)
        acc = zeros(1,5);
        for r = 1:sc.nR
            geo = precompute_route(sc, cfg, r, 300+r);
            res = simulate_route_improved(geo, sc, cfg, phy, schemes{a,1}, K, schemes{a,2});
            acc = acc + [res.rate, res.losOut, res.berOut2, res.meanBER, res.thr]/sc.nR;
        end
        fprintf('  %-22s: rate=%.3f/s  losOut=%.4f  ber>1e-2=%.4f  BER=%.2e  Thr=%.1f Mbps\n', ...
            schemes{a,3}, acc(1), acc(2), acc(3), acc(4), acc(5));
    end
end

fprintf('\n=== S2: High-Speed V2I (v = 24 m/s = 86.4 km/h, CTT = 16 & 32) ===\n');
cfgFast = cfg; cfgFast.speed = 24;
for K = [16 32]
    fprintf('--- CTT = %d, v = 24 m/s ---\n', K);
    for a = 1:size(schemes,1)
        acc = zeros(1,5);
        for r = 1:sc.nR
            geo = precompute_route(sc, cfgFast, r, 400+r);
            res = simulate_route_improved(geo, sc, cfgFast, phy, schemes{a,1}, K, schemes{a,2});
            acc = acc + [res.rate, res.losOut, res.berOut2, res.meanBER, res.thr]/sc.nR;
        end
        fprintf('  %-22s: rate=%.3f/s  losOut=%.4f  ber>1e-2=%.4f  BER=%.2e  Thr=%.1f Mbps\n', ...
            schemes{a,3}, acc(1), acc(2), acc(3), acc(4), acc(5));
    end
end

fprintf('\n=== S3: Dynamic Bus Blockage (20 dB) + 2.5x Radar Noise (CTT = 4 & 16) ===\n');
for K = [4 16]
    fprintf('--- CTT = %d ---\n', K);
    for a = 1:size(schemes,1)
        acc = zeros(1,5);
        for r = 1:sc.nR
            geo = precompute_route(sc, cfg, r, 500+r);
            geo = apply_dynamic_blockage(geo, 600+r, 20, 2.5);
            res = simulate_route_improved(geo, sc, cfg, phy, schemes{a,1}, K, schemes{a,2});
            acc = acc + [res.rate, res.losOut, res.berOut2, res.meanBER, res.thr]/sc.nR;
        end
        fprintf('  %-22s: rate=%.3f/s  losOut=%.4f  ber>1e-2=%.4f  BER=%.2e  Thr=%.1f Mbps\n', ...
            schemes{a,3}, acc(1), acc(2), acc(3), acc(4), acc(5));
    end
end
