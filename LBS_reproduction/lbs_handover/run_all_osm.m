%RUN_ALL_OSM  Full L1 + L2 + L3 reproduction on the REAL Shenzhen Bao'an
%   Stadium OpenStreetMap (data/baoan.osm) + 35 GHz 3D SBR/diffraction ray tracing.
%
%   Outputs saved to results_osm/:
%     - fig1_osm_scenario.png     Real Bao'an OSM buildings, roads, 9 gNBs, 6 routes
%     - fig5_maneuver_prob.png    Route 6 IMM-EKF maneuver probabilities (CTT = 16)
%     - fig6_ho_rate.png          Handover rate vs TTT / CTT
%     - fig7_interruption.png     Interruption time % + mean HO time inset
%     - fig8_outage.png           Outage probability (LoS, BER>1e-2, BER>1e-3)
%     - fig9_throughput.png       Average throughput vs TTT / CTT
%     - table3_ber.csv            Table III average BER across TTT / CTT
%     - all_osm_results.mat       Complete numerical archive

clear; close all;
root = fileparts(mfilename('fullpath'));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));
outDir = fullfile(root, 'results_osm_corrected');
if ~exist(outDir, 'dir'), mkdir(outDir); end

cfg = lbs_config();
if ~isempty(getenv('LBS_NMC'))
    cfg.nMC=str2double(getenv('LBS_NMC'));
    assert(isfinite(cfg.nMC) && cfg.nMC>=1 && cfg.nMC==fix(cfg.nMC),'Invalid LBS_NMC');
end
cfg.speed    = 14;       % 50.4 km/h urban arterial -> Route 4/5/6 reach T_max = 40 s
cfg.blockLen = 165;      % Bao'an avenue block spacing (~165-188 m)
sc = build_osm_scenario(cfg);

%% 1) Load 5G Toolbox NR PDSCH+LDPC LUT & 35 GHz OSM Ray-Tracing Cache
lutFile = fullfile(root, 'results', 'L3_phy_lut.mat');
if exist(lutFile, 'file')
    S = load(lutFile); phy = S.phy;
else
    phy = calibrate_nr_phy(cfg, lutFile);
end
rtCache = fullfile(root, 'results_osm', 'osm_raytrace_cache.mat');
rt = precompute_osm_raytrace(sc, cfg, rtCache);
fprintf('[1/5] Loaded 5G NR LUT (TBS=%d) & Bao''an 35 GHz raytrace (%d pts).\n', phy.tbs, size(rt.pts,1));

%% 2) L1 Interruption-Time Model
rng(cfg.seed);
N_L1 = 5e4;
T_comm = zeros(N_L1,1); T_isac = zeros(N_L1,1);
for n = 1:N_L1
    T_comm(n) = interruption_model('comm', cfg);
    T_isac(n) = interruption_model('isac', cfg);
end
meanTint_ms = [1e3*mean(T_comm), 1e3*mean(T_isac)];
fprintf('[2/5] Mean interruption: Comm = %.2f ms, ISAC = %.2f ms (%.1f%% reduction)\n', ...
    meanTint_ms(1), meanTint_ms(2), 100*(1 - meanTint_ms(2)/meanTint_ms(1)));

%% 3) Plot Fig. 1 (Real Bao'an OSM Scenario) & Fig. 5 (Route 6 Maneuver Probabilities)
fprintf('[3/5] Plotting real Bao''an Fig. 1 and Route 6 Fig. 5...\n');
plot_fig1_osm(sc, cfg, fullfile(outDir, 'fig1_osm_scenario.png'));

geo6 = precompute_route_osm(sc, rt, cfg, 6, 2006);
r6   = simulate_route(geo6, sc, cfg, phy, 'PROB', 16, 0, true);
fprintf('      Route 6 (CTT=16): %d handovers at t = [%s] s\n', ...
    r6.nHO, num2str(r6.rec.hoT, '%.2f '));
plot_fig5_osm(r6, cfg, fullfile(outDir, 'fig5_maneuver_prob.png'));

%% 4) Main Monte-Carlo Sweep on Real Bao'an Ray-Traced Channels
algs = {
    'A3',   1, 'Comm-RSRPoffset=1dB'
    'A3',   3, 'Comm-RSRPoffset=3dB'
    'DIST', 0, 'ISAC Distance-based'
    'PROB', 0, 'ISAC Probability (adapted)'
    };
nA = size(algs, 1);
Ks = cfg.TTTlist;
nK = numel(Ks);
nRuns = sc.nR * cfg.nMC;

fprintf('[4/5] Precomputing %d paired real-map channel realisations...\n', nRuns);
geos = cell(sc.nR, cfg.nMC);
for r = 1:sc.nR
    for m = 1:cfg.nMC
        geos{r,m} = precompute_route_osm(sc, rt, cfg, r, 8000 + 100*r + m);
    end
end

runRecords=cell(nA,nK,sc.nR,cfg.nMC);
M.rate    = zeros(nA, nK);
M.intPct  = zeros(nA, nK);
M.losOut  = zeros(nA, nK);
M.berOut2 = zeros(nA, nK);
M.berOut3 = zeros(nA, nK);
M.ber     = zeros(nA, nK);
M.thr     = zeros(nA, nK);

tSw = tic;
for a = 1:nA
    for ki = 1:nK
        K = Ks(ki);
        acc = zeros(1,7);
        for r = 1:sc.nR
            for m = 1:cfg.nMC
                res = simulate_route(geos{r,m}, sc, cfg, phy, algs{a,1}, K, algs{a,2}, false);
                runRecords{a,ki,r,m}=res;
                acc = acc + [res.rate, res.intPct, res.losOut, res.berOut2, res.berOut3, res.meanBER, res.thr];
            end
        end
        acc = acc / nRuns;
        M.rate(a,ki)    = acc(1);
        M.intPct(a,ki)  = acc(2);
        M.losOut(a,ki)  = acc(3);
        M.berOut2(a,ki) = acc(4);
        M.berOut3(a,ki) = acc(5);
        M.ber(a,ki)     = acc(6);
        M.thr(a,ki)     = acc(7);
    end
    fprintf('      Finished %-24s (%.1f s)\n', algs{a,3}, toc(tSw));
end

%% 5) Save Figures 6-9 and Table III
fprintf('[5/5] Saving real-map Figures 6-9 and Table III...\n');
labels = algs(:,3);
plot_fig6_osm(Ks, M.rate, labels, fullfile(outDir, 'fig6_ho_rate.png'));
plot_fig7_osm(Ks, M.intPct, meanTint_ms, labels, fullfile(outDir, 'fig7_interruption.png'));
plot_fig8_osm(Ks, M, labels, fullfile(outDir, 'fig8_outage.png'));
plot_fig9_osm(Ks, M.thr, labels, fullfile(outDir, 'fig9_throughput.png'));

colNames = compose("K_%d", Ks);
T3 = array2table(M.ber, 'RowNames', labels, 'VariableNames', colNames);
writetable(T3, fullfile(outDir, 'table3_ber.csv'), 'WriteRowNames', true);
fprintf('\n=========== REAL BAO''AN OSM TABLE III: Average BER across TTT/CTT ===========\n');
fprintf('%-26s', 'HO Algorithm');
for ki = 1:nK, fprintf('%12d', Ks(ki)); end
fprintf('\n');
for a = 1:nA
    fprintf('%-26s', labels{a});
    for ki = 1:nK, fprintf('%12.2e', M.ber(a,ki)); end
    fprintf('\n');
end
fprintf('==============================================================================\n');

metadata=reproduction_metadata(cfg);
save(fullfile(outDir, 'all_osm_results.mat'), 'cfg', 'sc', 'Ks', 'labels', 'M', 'meanTint_ms', 'r6','runRecords','metadata');
fprintf('Saved all real-map outputs to %s\n', outDir);

% =========================================================================
function plot_fig1_osm(sc, cfg, fn)
f = figure('Visible','off','Position',[60 60 920 740],'Color',[0.97 0.97 0.96]);
hold on; box on; axis equal;
mp = sc.map2d;

% Stadiums & pitches
for k = 1:numel(mp.stadiums)
    st = mp.stadiums(k);
    if numel(st.x) >= 3
        patch(st.x, st.y, [0.83 0.92 0.80], 'EdgeColor',[0.68 0.82 0.65], 'HandleVisibility','off');
    end
end
% OSM road network
for k = 1:numel(mp.roads)
    rd = mp.roads(k);
    lw = 2.2;
    if contains(rd.type, 'primary'), lw = 4.2; elseif contains(rd.type, 'secondary'), lw = 3.2; end
    plot(rd.x, rd.y, '-', 'Color', [0.82 0.80 0.76], 'LineWidth', lw, 'HandleVisibility','off');
end
% 3D OSM buildings shaded by height
cmap = parula(64);
for k = 1:numel(mp.buildings)
    b = mp.buildings(k);
    ci = max(1, min(64, round(1 + 63*(min(b.h,105)-6)/99)));
    fc = 0.55*cmap(ci,:) + 0.45*[0.78 0.80 0.85];
    patch(b.x, b.y, fc, 'EdgeColor',[0.38 0.42 0.48], 'LineWidth',0.8, 'HandleVisibility','off');
end

% 6 branching routes
cols = [0.90 0.45 0.05; 0.35 0.72 0.20; 0.85 0.15 0.25; 0.78 0.62 0.05; 0.12 0.38 0.85; 0.05 0.68 0.72];
hR = gobjects(sc.nR, 1);
for r = 1:sc.nR
    tr = route_trajectory(sc.routes{r}, cfg, cfg.imm.turnRadius);
    tt = linspace(0, tr.T, 320);
    P = zeros(2, numel(tt));
    for i = 1:numel(tt), P(:,i) = tr.eval(tt(i)); end
    off = (r - 3.5)*1.1;
    hR(r) = plot(P(1,:)+off, P(2,:)-off, '-', 'Color', cols(r,:), 'LineWidth', 2.3, ...
        'DisplayName', sprintf('Route %d (%.0fs)', r, tr.T));
    plot(P(1,end)+off, P(2,end)-off, 's', 'Color', cols(r,:), 'MarkerFaceColor', cols(r,:), ...
        'MarkerSize', 5.5, 'HandleVisibility','off');
end
p0 = sc.routes{1}(1,:);
hStart = plot(p0(1), p0(2), 'kp', 'MarkerFaceColor',[0.1 0.8 0.2], 'MarkerSize', 13, ...
    'DisplayName', 'Vehicle Start (Connected)');

% 9 roadside gNBs
isRoof = sc.gNB(:,3) >= 18;
hG1 = scatter(sc.gNB(~isRoof,1), sc.gNB(~isRoof,2), 95, '^', 'MarkerFaceColor',[0.88 0.15 0.15], ...
    'MarkerEdgeColor','k', 'LineWidth',1.1, 'DisplayName','Street-level gNB (8-12 m)');
hG2 = scatter(sc.gNB(isRoof,1), sc.gNB(isRoof,2), 115, 'p', 'MarkerFaceColor',[0.15 0.35 0.90], ...
    'MarkerEdgeColor','k', 'LineWidth',1.1, 'DisplayName','Rooftop gNB (20-22 m)');
for g = 1:sc.nG
    text(sc.gNB(g,1)+6, sc.gNB(g,2)+6, sprintf('gNB%d (%dm)', g, sc.gNB(g,3)), ...
        'FontSize',8.5, 'FontWeight','bold', 'BackgroundColor',[1 1 1 0.80], 'Margin',1);
end

% Key landmark annotations
text(-95, 75, 'Bao''an Stadium', 'FontSize',9.5, 'FontWeight','bold', 'Color',[0.15 0.45 0.15]);
text(65, 295, 'Bao''an Gymnasium (31m)', 'FontSize',8.5, 'Color',[0.25 0.28 0.35]);
text(295, 35, 'High-Rise Cluster (29-32F)', 'FontSize',8.5, 'FontWeight','bold', 'Color',[0.20 0.25 0.45]);

xlim([-180 420]); ylim([-210 350]);
xlabel('East x (m) wrt 113.8780^\circE'); ylabel('North y (m) wrt 22.5605^\circN');
title('Fig. 1 Reproduction on Real Shenzhen Bao''an OSM (9 gNBs, 6 Branching Routes, 35 GHz)');
legend([hStart; hG1; hG2; hR], 'Location','eastoutside');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig5_osm(r6, cfg, fn)
f = figure('Visible','off','Position',[80 80 820 400],'Color','w');
hold on; grid on; box on;
Ni = cfg.nMeasPerBlock; N = size(r6.rec.p, 2);
t = r6.rec.measurementT;
upd = r6.rec.upd;
pAct = r6.rec.p; pAct(:, ~upd) = NaN;
pIdle = r6.rec.p; pIdle(:, upd) = NaN;
cols = [0.00 0.45 0.74; 0.85 0.33 0.10; 0.15 0.65 0.25];
names = {'Straight', 'Turn Left', 'Turn Right'};
h = gobjects(3,1);
for m = 1:3
    h(m) = plot(t, pAct(m,:), '-', 'Color', cols(m,:), 'LineWidth', 1.9, 'DisplayName', names{m});
    plot(t, pIdle(m,:), '--', 'Color', cols(m,:), 'LineWidth', 1.2, 'HandleVisibility', 'off');
end
for k = 1:numel(r6.rec.hoT)
    xline(r6.rec.hoT(k), ':k', sprintf('HO#%d (%d\\rightarrow%d)', k, r6.rec.hoPair(k,1), r6.rec.hoPair(k,2)), ...
        'LineWidth', 1.3, 'LabelVerticalAlignment','bottom', 'FontSize', 9);
end
ylim([-0.03 1.05]); xlim([0 r6.T]);
xlabel('Simulation Time (s)'); ylabel('Maneuver Probability');
title('Cartesian IMM Adaptation on Bao''an OSM: Route 6, CTT = 16');
legend(h, 'Location', 'east');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig6_osm(Ks, rate, labels, fn)
f = figure('Visible','off','Position',[80 80 680 440],'Color','w');
hold on; grid on; box on; st = styleSpec(); x = 1:numel(Ks);
for a = 1:4
    plot(x, rate(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(gca, 'XTick', x, 'XTickLabel', string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)'); ylabel('Handover Rate (s^{-1})');
title('Fig. 6 (Real Bao''an OSM + 35 GHz Raytrace): Handover Rate');
legend(labels, 'Location', 'northeast');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig7_osm(Ks, intPct, meanTint_ms, labels, fn)
f = figure('Visible','off','Position',[80 80 700 450],'Color','w');
ax1 = axes(f); hold(ax1,'on'); grid(ax1,'on'); box(ax1,'on'); st = styleSpec(); x = 1:numel(Ks);
for a = 1:4
    plot(ax1, x, intPct(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(ax1, 'XTick', x, 'XTickLabel', string(Ks));
xlabel(ax1, 'TTT (\times 20 ms) / CTT (counts)'); ylabel(ax1, 'Interruption Time Percentage (%)');
title(ax1, 'Fig. 7 (Real Bao''an OSM + 35 GHz Raytrace): Interruption Time %');
legend(ax1, labels, 'Location', 'northeast');

ax2 = axes(f, 'Position', [0.54 0.42 0.31 0.28]);
b = bar(ax2, categorical({'Comm-only','ISAC'}), meanTint_ms, 0.55);
b.FaceColor = 'flat'; b.CData = [0.20 0.45 0.78; 0.85 0.30 0.15];
ylabel(ax2, 'Avg. HO Time (ms)', 'FontSize', 8.5); ylim(ax2, [0 max(meanTint_ms)*1.28]); grid(ax2,'on');
text(ax2, 1, meanTint_ms(1)+2, sprintf('%.1f ms', meanTint_ms(1)), 'HorizontalAlignment','center','FontSize',8.5,'FontWeight','bold');
text(ax2, 2, meanTint_ms(2)+2, sprintf('%.1f ms', meanTint_ms(2)), 'HorizontalAlignment','center','FontSize',8.5,'FontWeight','bold');
title(ax2, 'Mean Interruption / HO', 'FontSize', 8.5);
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig8_osm(Ks, M, labels, fn)
f = figure('Visible','off','Position',[60 60 1120 380],'Color','w');
st = styleSpec(); x = 1:numel(Ks);
mats = {M.losOut, M.berOut2, M.berOut3};
tits = {'(a) Absence of LoS Path', '(b) BER > 10^{-2}', '(c) BER > 10^{-3}'};
for p = 1:3
    subplot(1,3,p); hold on; grid on; box on; Y = mats{p};
    for a = 1:4
        plot(x, 100*Y(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
            'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.8, 'MarkerSize', 6.5);
    end
    set(gca, 'XTick', x, 'XTickLabel', string(Ks));
    xlabel('TTT (\times 20 ms) / CTT'); ylabel('Outage Probability (%)'); title(tits{p});
    if p == 1, legend(labels, 'Location', 'northwest', 'FontSize', 8); end
end
sgtitle('Fig. 8 (Real Bao''an OSM + 35 GHz Raytrace): Outage Probability');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig9_osm(Ks, thr, labels, fn)
f = figure('Visible','off','Position',[80 80 680 440],'Color','w');
hold on; grid on; box on; st = styleSpec(); x = 1:numel(Ks);
for a = 1:4
    plot(x, thr(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(gca, 'XTick', x, 'XTickLabel', string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)'); ylabel('Average Throughput (Mbps)');
title('Fig. 9 (Real Bao''an OSM + 35 GHz Raytrace): System Throughput');
legend(labels, 'Location', 'southeast');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function st = styleSpec()
st.col = [0.00 0.45 0.74; 0.30 0.65 0.90; 0.85 0.33 0.10; 0.15 0.65 0.25];
st.mk  = {'o', 's', '^', 'd'};
st.ls  = {'--', '-.', '-', '-'};
end
