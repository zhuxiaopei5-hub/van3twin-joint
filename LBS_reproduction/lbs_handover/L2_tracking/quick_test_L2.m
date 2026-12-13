%QUICK_TEST_L2  Smoke test across all 6 routes and TTT/CTT settings.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));
cfg = lbs_config(); sc = build_scenario(cfg);
S = load(fullfile(root,'results','L3_phy_lut.mat')); phy = S.phy;

% Check Route 6 PROB (CTT=16) specifically (paper Fig. 5 target: 3 HOs over 40s)
geo6 = precompute_route(sc, cfg, 6, 106);
r6 = simulate_route(geo6, sc, cfg, phy, 'PROB', 16, 0, true);
fprintf('Route 6 PROB (CTT=16): nHO=%d, pairs:\n', r6.nHO);
for k = 1:numel(r6.rec.hoT)
    fprintf('  HO#%d at t=%.2fs: gNB %d -> gNB %d\n', k, r6.rec.hoT(k), r6.rec.hoPair(k,1), r6.rec.hoPair(k,2));
end

algs = {'A3',1,'Comm 1dB'; 'A3',3,'Comm 3dB'; 'DIST',0,'ISAC-Dist'; 'PROB',0,'ISAC-Prob'};
Ks = cfg.TTTlist;
fprintf('\nAverage over 6 routes (single seed check):\n');
for a = 1:size(algs,1)
    fprintf('=== %s ===\n', algs{a,3});
    for ki = 1:numel(Ks)
        K = Ks(ki);
        rate=0; ip=0; lo=0; bo2=0; bo3=0; ber=0; thr=0;
        for r = 1:sc.nR
            geo = precompute_route(sc, cfg, r, 200+r);
            res = simulate_route(geo, sc, cfg, phy, algs{a,1}, K, algs{a,2});
            rate = rate + res.rate/sc.nR;
            ip   = ip   + res.intPct/sc.nR;
            lo   = lo   + res.losOut/sc.nR;
            bo2  = bo2  + res.berOut2/sc.nR;
            bo3  = bo3  + res.berOut3/sc.nR;
            ber  = ber  + res.meanBER/sc.nR;
            thr  = thr  + res.thr/sc.nR;
        end
        fprintf('  K=%2d: rate=%.3f/s  intPct=%.2f%%  losOut=%.4f  ber>1e-2=%.4f  ber>1e-3=%.4f  BER=%.2e  Thr=%.1f Mbps\n', ...
            K, rate, ip, lo, bo2, bo3, ber, thr);
    end
end
