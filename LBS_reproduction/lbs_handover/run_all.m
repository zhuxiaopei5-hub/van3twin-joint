%RUN_ALL  Master reproduction script for:
%   "Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks"
%   (Yunxin Li, Fan Liu, Haoqiu Xiong, Zhenkun Wang, Narengerile, Christos Masouros,
%    arXiv:2511.05195)
%
%   Generates:
%     - results/L1_interruption.png       (Table I/II interruption breakdown)
%     - results/fig1_scenario.png         (9-gNB urban layout & 6 routes)
%     - results/fig5_maneuver_prob.png    (Maneuver probabilities on Route 6, CTT=16)
%     - results/fig6_ho_rate.png          (HO rate vs TTT/CTT)
%     - results/fig7_interruption.png     (Interruption time % + mean duration inset)
%     - results/fig8_outage.png           (Outage: LoS, BER>1e-2, BER>1e-3)
%     - results/fig9_throughput.png       (System throughput vs TTT/CTT)
%     - results/ablation_imm_mixing.png   (Paper non-mixing IMM vs standard mixing IMM)
%     - results/table3_ber.csv            (Table III: average BER comparison)
%     - results/all_results.mat           (All numerical arrays)

clear; close all;
root = fileparts(mfilename('fullpath'));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));
outDir = fullfile(root, 'results_corrected');
if ~exist(outDir, 'dir'), mkdir(outDir); end

cfg = lbs_config();
if ~isempty(getenv('LBS_NMC'))
    cfg.nMC=str2double(getenv('LBS_NMC'));
    assert(isfinite(cfg.nMC) && cfg.nMC>=1 && cfg.nMC==fix(cfg.nMC),'Invalid LBS_NMC');
end
sc  = build_scenario(cfg);

%% 1) Load or calibrate 5G Toolbox NR PDSCH+LDPC PHY table
lutFile = fullfile(root, 'results', 'L3_phy_lut.mat');
if exist(lutFile, 'file')
    S = load(lutFile); phy = S.phy;
    fprintf('[1/5] Loaded 5G Toolbox NR PDSCH LUT (TBS = %d bits).\n', phy.tbs);
else
    fprintf('[1/5] Calibrating 5G Toolbox NR PDSCH LUT...\n');
    phy = calibrate_nr_phy(cfg, lutFile);
end

%% 2) L1 Interruption-Time Monte Carlo
fprintf('[2/5] Running L1 interruption-time model...\n');
rng(cfg.seed);
N_L1 = 5e4;
T_comm = zeros(N_L1,1); T_isac = zeros(N_L1,1);
for n = 1:N_L1
    T_comm(n) = interruption_model('comm', cfg);
    T_isac(n) = interruption_model('isac', cfg);
end
meanTint_ms = [1e3*mean(T_comm), 1e3*mean(T_isac)];
fprintf('      Mean interruption: Comm-only = %.2f ms, Sensing-assisted = %.2f ms (%.1f%% reduction)\n', ...
    meanTint_ms(1), meanTint_ms(2), 100*(1 - meanTint_ms(2)/meanTint_ms(1)));

%% 3) Plot Fig. 1 (Scenario) and Fig. 5 (Maneuver probabilities along Route 6)
fprintf('[3/5] Generating Fig. 1 (Scenario) and Fig. 5 (Route 6 maneuver probabilities)...\n');
plot_fig1(sc, cfg, fullfile(outDir, 'fig1_scenario.png'));

geo6 = precompute_route(sc, cfg, 6, 1006);
r6   = simulate_route(geo6, sc, cfg, phy, 'PROB', 16, 0, true);
fprintf('      Route 6 (CTT=16): %d handovers at t = [%s] s\n', ...
    r6.nHO, num2str(r6.rec.hoT, '%.2f '));
plot_fig5(r6, cfg, fullfile(outDir, 'fig5_maneuver_prob.png'));

%% 4) Main Monte-Carlo sweep across 6 routes x nMC seeds x 4 schemes x 6 TTT/CTT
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

fprintf('[4/5] Running main L2+L3 sweep: %d routes x %d seeds = %d runs per point...\n', ...
    sc.nR, cfg.nMC, nRuns);

% Precompute all route/channel realisations (paired common random numbers)
geos = cell(sc.nR, cfg.nMC);
for r = 1:sc.nR
    for m = 1:cfg.nMC
        geos{r,m} = precompute_route(sc, cfg, r, 5000 + 100*r + m);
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

tSweep = tic;
for a = 1:nA
    for ki = 1:nK
        K = Ks(ki);
        acc = zeros(1, 7);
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
    fprintf('      Finished %-24s (%.1f s)\n', algs{a,3}, toc(tSweep));
end

% Ablation: standard IMM with mixing step (cfg.imm.mixing = true)
cfgMix = cfg; cfgMix.imm.mixing = true;
mixRate = zeros(1,nK); mixBER = zeros(1,nK); mixThr = zeros(1,nK);
for ki = 1:nK
    acc = zeros(1,3);
    for r = 1:sc.nR
        for m = 1:cfg.nMC
            res = simulate_route(geos{r,m}, sc, cfgMix, phy, 'PROB', Ks(ki), 0, false);
            acc = acc + [res.rate, res.meanBER, res.thr];
        end
    end
    acc = acc / nRuns;
    mixRate(ki) = acc(1); mixBER(ki) = acc(2); mixThr(ki) = acc(3);
end

%% 5) Export Table III and plot Figs. 6, 7, 8, 9 + Ablation
fprintf('[5/5] Saving Table III and Figures 6-9...\n');
labels = algs(:,3);
plot_fig6(Ks, M.rate, labels, fullfile(outDir, 'fig6_ho_rate.png'));
plot_fig7(Ks, M.intPct, meanTint_ms, labels, fullfile(outDir, 'fig7_interruption.png'));
plot_fig8(Ks, M, labels, fullfile(outDir, 'fig8_outage.png'));
plot_fig9(Ks, M.thr, labels, fullfile(outDir, 'fig9_throughput.png'));
plot_ablation(Ks, M, mixRate, mixBER, mixThr, fullfile(outDir, 'ablation_imm_mixing.png'));

% Print & save Table III
colNames = compose("K_%d", Ks);
T3 = array2table(M.ber, 'RowNames', labels, 'VariableNames', colNames);
writetable(T3, fullfile(outDir, 'table3_ber.csv'), 'WriteRowNames', true);
fprintf('\n================ TABLE III: Average BER across TTT(x20ms)/CTT ================\n');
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
save(fullfile(outDir, 'all_results.mat'), 'cfg', 'sc', 'Ks', 'labels', 'M', ...
    'meanTint_ms', 'r6', 'mixRate', 'mixBER', 'mixThr', 'runRecords','metadata');
fprintf('All results saved to %s\n', outDir);

% =========================================================================
% Plotting helpers
% =========================================================================
function plot_fig1(sc, cfg, fn)
f = figure('Visible','off','Position',[80 80 760 660],'Color','w');
hold on; box on; axis equal;
for k = 1:size(sc.buildings,1)
    b = sc.buildings(k,:);
    patch([b(1) b(2) b(2) b(1)], [b(3) b(3) b(4) b(4)], [0.88 0.89 0.92], ...
        'EdgeColor',[0.65 0.68 0.72],'LineWidth',1);
end
cols = lines(sc.nR);
hR = gobjects(sc.nR,1);
for r = 1:sc.nR
    tr = route_trajectory(sc.routes{r}, cfg, cfg.imm.turnRadius);
    tt = linspace(0, tr.T, 300);
    P = zeros(2,numel(tt));
    for i = 1:numel(tt), P(:,i) = tr.eval(tt(i)); end
    off = (r - 3.5)*0.9;   % slight visual lane offset for clarity
    hR(r) = plot(P(1,:)+off, P(2,:)+off, '-', 'Color', cols(r,:), 'LineWidth', 1.8, ...
        'DisplayName', sprintf('Route %d', r));
    plot(P(1,1)+off, P(2,1)+off, 'o', 'Color', cols(r,:), 'MarkerFaceColor', cols(r,:), 'MarkerSize', 5, 'HandleVisibility','off');
end
isRoof = sc.gNB(:,3) >= 18;
hG1 = scatter(sc.gNB(~isRoof,1), sc.gNB(~isRoof,2), 90, '^', 'MarkerFaceColor',[0.85 0.15 0.15], ...
    'MarkerEdgeColor','k','LineWidth',1.1,'DisplayName','Street-level gNB (8-12 m)');
hG2 = scatter(sc.gNB(isRoof,1), sc.gNB(isRoof,2), 100, 'p', 'MarkerFaceColor',[0.10 0.35 0.85], ...
    'MarkerEdgeColor','k','LineWidth',1.1,'DisplayName','Rooftop gNB (20-22 m)');
for g = 1:sc.nG
    text(sc.gNB(g,1)+5, sc.gNB(g,2)+5, sprintf('gNB%d (%dm)', g, sc.gNB(g,3)), ...
        'FontSize',8.5,'FontWeight','bold','BackgroundColor',[1 1 1 0.75],'Margin',1);
end
xlim(sc.xLim); ylim(sc.yLim);
xlabel('x (m)'); ylabel('y (m)');
title('Simulated 9-gNB Urban V2I Scenario and 6 Vehicular Routes (cf. Fig. 1)');
legend([hG1; hG2; hR], 'Location','eastoutside');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig5(r6, cfg, fn)
f = figure('Visible','off','Position',[80 80 820 400],'Color','w');
hold on; grid on; box on;
Ni = cfg.nMeasPerBlock;
N = size(r6.rec.p, 2);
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
title('Cartesian IMM Adaptation: Maneuver Probabilities (Route 6, CTT = 16)');
legend(h, 'Location', 'east');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig6(Ks, rate, labels, fn)
f = figure('Visible','off','Position',[80 80 680 440],'Color','w');
hold on; grid on; box on;
st = styleSpec();
x = 1:numel(Ks);
for a = 1:4
    plot(x, rate(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(gca, 'XTick', x, 'XTickLabel', string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)');
ylabel('Handover Rate (s^{-1})');
title('Fig. 6 Reproduction: Handover Rate across TTT / CTT');
legend(labels, 'Location', 'northeast');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig7(Ks, intPct, meanTint_ms, labels, fn)
f = figure('Visible','off','Position',[80 80 700 450],'Color','w');
ax1 = axes(f); hold(ax1,'on'); grid(ax1,'on'); box(ax1,'on');
st = styleSpec();
x = 1:numel(Ks);
for a = 1:4
    plot(ax1, x, intPct(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(ax1, 'XTick', x, 'XTickLabel', string(Ks));
xlabel(ax1, 'TTT (\times 20 ms) / CTT (counts)');
ylabel(ax1, 'Interruption Time Percentage (%)');
title(ax1, 'Fig. 7 Reproduction: Interruption Time Percentage across TTT / CTT');
legend(ax1, labels, 'Location', 'northeast');

% Inset: mean single-HO interruption time (ms)
ax2 = axes(f, 'Position', [0.54 0.42 0.31 0.28]);
b = bar(ax2, categorical({'Comm-only','ISAC'}), meanTint_ms, 0.55);
b.FaceColor = 'flat'; b.CData = [0.20 0.45 0.78; 0.85 0.30 0.15];
ylabel(ax2, 'Avg. HO Time (ms)', 'FontSize', 8.5);
ylim(ax2, [0 max(meanTint_ms)*1.28]); grid(ax2,'on');
text(ax2, 1, meanTint_ms(1)+2, sprintf('%.1f ms', meanTint_ms(1)), 'HorizontalAlignment','center','FontSize',8.5,'FontWeight','bold');
text(ax2, 2, meanTint_ms(2)+2, sprintf('%.1f ms', meanTint_ms(2)), 'HorizontalAlignment','center','FontSize',8.5,'FontWeight','bold');
title(ax2, 'Mean Interruption / HO', 'FontSize', 8.5);
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig8(Ks, M, labels, fn)
f = figure('Visible','off','Position',[60 60 1120 380],'Color','w');
st = styleSpec();
x = 1:numel(Ks);
mats = {M.losOut, M.berOut2, M.berOut3};
tits = {'(a) Absence of LoS Path', '(b) BER > 10^{-2}', '(c) BER > 10^{-3}'};
for p = 1:3
    subplot(1,3,p); hold on; grid on; box on;
    Y = mats{p};
    for a = 1:4
        plot(x, 100*Y(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
            'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.8, 'MarkerSize', 6.5);
    end
    set(gca, 'XTick', x, 'XTickLabel', string(Ks));
    xlabel('TTT (\times 20 ms) / CTT');
    ylabel('Outage Probability (%)');
    title(tits{p});
    if p == 1, legend(labels, 'Location', 'northwest', 'FontSize', 8); end
end
sgtitle('Fig. 8 Reproduction: Outage Probability under Three Definitions');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_fig9(Ks, thr, labels, fn)
f = figure('Visible','off','Position',[80 80 680 440],'Color','w');
hold on; grid on; box on;
st = styleSpec();
x = 1:numel(Ks);
for a = 1:4
    plot(x, thr(a,:), st.ls{a}, 'Color', st.col(a,:), 'Marker', st.mk{a}, ...
        'MarkerFaceColor', st.col(a,:), 'LineWidth', 1.9, 'MarkerSize', 7);
end
set(gca, 'XTick', x, 'XTickLabel', string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)');
ylabel('Average Throughput (Mbps)');
title('Fig. 9 Reproduction: System Throughput across TTT / CTT');
legend(labels, 'Location', 'southeast');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_ablation(Ks, M, mixRate, mixBER, mixThr, fn)
f = figure('Visible','off','Position',[80 80 960 350],'Color','w');
x = 1:numel(Ks);
subplot(1,3,1); hold on; grid on; box on;
plot(x, M.rate(4,:), '-o', 'LineWidth',1.8); plot(x, mixRate, '--s', 'LineWidth',1.8);
set(gca,'XTick',x,'XTickLabel',string(Ks)); xlabel('CTT'); ylabel('HO Rate (s^{-1})'); title('HO Rate');
legend({'Adapted IMM (no mixing)','Standard IMM (with mixing)'},'Location','best','FontSize',8);
subplot(1,3,2); hold on; grid on; box on;
plot(x, M.ber(4,:), '-o', 'LineWidth',1.8); plot(x, mixBER, '--s', 'LineWidth',1.8);
set(gca,'XTick',x,'XTickLabel',string(Ks)); xlabel('CTT'); ylabel('Average BER'); title('Average BER');
subplot(1,3,3); hold on; grid on; box on;
plot(x, M.thr(4,:), '-o', 'LineWidth',1.8); plot(x, mixThr, '--s', 'LineWidth',1.8);
set(gca,'XTick',x,'XTickLabel',string(Ks)); xlabel('CTT'); ylabel('Throughput (Mbps)'); title('Throughput');
sgtitle('Ablation: Cartesian adaptation: effect of standard IMM mixing');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function st = styleSpec()
st.col = [0.00 0.45 0.74; 0.30 0.65 0.90; 0.85 0.33 0.10; 0.15 0.65 0.25];
st.mk  = {'o', 's', '^', 'd'};
st.ls  = {'--', '-.', '-', '-'};
end
