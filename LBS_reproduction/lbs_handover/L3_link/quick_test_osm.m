%QUICK_TEST_OSM  Smoke test of all 4 HO schemes on real Bao'an 35 GHz ray-traced channels.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));

cfg = lbs_config();
cfg.speed    = 14;       % 50.4 km/h urban arterial -> Route 4/5/6 ~ 40 s
cfg.blockLen = 165;      % typical Bao'an intersection spacing (167-189 m)
sc  = build_osm_scenario(cfg);
Srt = load(fullfile(root,'results_osm','osm_raytrace_cache.mat')); rt = Srt.rt;
Sph = load(fullfile(root,'results','L3_phy_lut.mat')); phy = Sph.phy;

for r = 1:sc.nR
    geo = precompute_route_osm(sc, rt, cfg, r, 700+r);
    rD  = simulate_route(geo, sc, cfg, phy, 'DIST', 16, 0, true);
    rP  = simulate_route(geo, sc, cfg, phy, 'PROB', 16, 0, true);
    fprintf('Route %d (T=%.1fs) | DIST nHO=%d | PROB nHO=%d pairs: ', r, geo.T, rD.nHO, rP.nHO);
    for k = 1:numel(rP.rec.hoT)
        fprintf('[t=%.1fs %d->%d] ', rP.rec.hoT(k), rP.rec.hoPair(k,1), rP.rec.hoPair(k,2));
    end
    fprintf('\n');
end

algs = {'A3',1,'Comm 1dB'; 'A3',3,'Comm 3dB'; 'DIST',0,'ISAC-Dist'; 'PROB',0,'ISAC-Prob'};
Ks = cfg.TTTlist;
for a = 1:size(algs,1)
    fprintf('=== %s ===\n', algs{a,3});
    for ki = 1:numel(Ks)
        K = Ks(ki); acc = zeros(1,7);
        for r = 1:sc.nR
            geo = precompute_route_osm(sc, rt, cfg, r, 800+r);
            res = simulate_route(geo, sc, cfg, phy, algs{a,1}, K, algs{a,2});
            acc = acc + [res.rate, res.intPct, res.losOut, res.berOut2, res.berOut3, res.meanBER, res.thr]/sc.nR;
        end
        fprintf('  K=%2d: rate=%.3f/s int=%.2f%% losOut=%.4f ber>1e-2=%.4f BER=%.2e Thr=%.1f Mbps\n', ...
            K, acc(1), acc(2), acc(3), acc(4), acc(6), acc(7));
    end
end
