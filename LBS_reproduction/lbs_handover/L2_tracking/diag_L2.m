%DIAG_L2  Print HO events for one route and algorithm (debug helper).
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));
cfg = lbs_config(); sc = build_scenario(cfg);
S = load(fullfile(root,'results','L3_phy_lut.mat')); phy = S.phy;
if ~exist('routes','var'), routes = 1:6; end
if ~exist('algos','var'), algos = {'DIST','PROB'}; end
if ~exist('Kd','var'), Kd = 4; end
for r = routes
    geo = precompute_route(sc, cfg, r, 200+r);
    for a = 1:numel(algos)
        res = simulate_route(geo, sc, cfg, phy, algos{a}, Kd, 3, true);
        s = res.rec.serv; ch = find(diff(s) ~= 0) + 1;
        fprintf('Route %d %s: ', r, algos{a});
        for k = ch
            p = geo.pos(:,1,k);
            fprintf('[t=%.2f %d->%d @(%.0f,%.0f) los=%d] ', (k-1)*cfg.dT, s(k-1), s(k), p(1), p(2), ...
                s(k)>0 && geo.los(max(s(k),1),k));
        end
        fprintf('\n');
    end
end
