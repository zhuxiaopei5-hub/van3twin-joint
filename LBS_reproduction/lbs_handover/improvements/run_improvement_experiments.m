%RUN_IMPROVEMENT_EXPERIMENTS  Comprehensive paired evaluation & ablation of
%   CR-LBS (Confidence- & Readiness-Aware Look-Before-Switch) vs baselines:
%     1) Comm-A3 (offset = 3 dB)
%     2) ISAC-Dist (Paper Alg. 1)
%     3) ISAC-Prob (Paper Alg. 2)
%     4) Prob+CS   (Ablation: Confidence-Margin + Speed-Scaled IMM/Accumulator)
%     5) CR-LBS    (Proposed Full: Prob+CS + Xn Target Echo-Readiness Gate + Look-Ahead Beam)
%
%   Three benchmark suites (paired Common Random Numbers, 6 routes x 15 seeds = 90 runs/pt):
%     Exp 1: High-Mobility Speed Sweep (v = 8..30 m/s = 28.8..108 km/h, CTT/TTT = 16)
%     Exp 2: Urban Street-Canyon Dynamic Bus Blockage (20 dB) + 2.5x Radar Noise (CTT = 0..32)
%     Exp 3: Real Shenzhen Bao'an OSM (35 GHz Raytrace) High-Speed + Blockage Stress (v = 22 m/s)

clear; close all;
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'), fullfile(root,'improvements'));

outDir = fullfile(root, 'results_imp_corrected');
if ~exist(outDir, 'dir'), mkdir(outDir); end

cfgBase = lbs_config();
cfgBase.nMC = 15;
if ~isempty(getenv('LBS_NMC'))
    cfgBase.nMC=str2double(getenv('LBS_NMC'));
    assert(isfinite(cfgBase.nMC) && cfgBase.nMC>=1 && cfgBase.nMC==fix(cfgBase.nMC),'Invalid LBS_NMC');
end                          % 6 * 15 = 90 paired trajectories per point
S = load(fullfile(root,'results','L3_phy_lut.mat')); phy = S.phy;

algs = {
    'A3',      3, 'Comm-A3 (3dB)'
    'DIST',    0, 'ISAC-Dist'
    'PROB',    0, 'ISAC-Prob (adapted)'
    'PROB_CS', 0, 'Prob+CS (Ablation)'
    'CRLBS',   0, 'CR-LBS (Proposed)'
    };
nA = size(algs, 1);
labels = algs(:,3);

%% ========================================================================
%  EXP 1: Vehicle Speed Sweep (28.8 km/h to 108 km/h) at CTT / TTT = 16
% =========================================================================
speeds = [8 12 16 20 24 28];               % m/s (28.8 .. 100.8 km/h)
nV = numel(speeds);
sc1 = build_scenario(cfgBase);
nRuns = sc1.nR * cfgBase.nMC;

fprintf('[Exp 1/3] Speed sweep v = [8..28] m/s (CTT=16, %d runs/pt)...\n', nRuns);
E1.out2 = zeros(nA, nV); E1.ber = zeros(nA, nV); E1.thr = zeros(nA, nV); E1.rate = zeros(nA, nV);
E1.pairBER = zeros(nA, nRuns, nV); E1.pairThr = zeros(nA, nRuns, nV);

t0 = tic;
for vi = 1:nV
    cfgV = cfgBase; cfgV.speed = speeds(vi);
    geos = cell(sc1.nR, cfgV.nMC);
    for r = 1:sc1.nR
        for m = 1:cfgV.nMC
            geos{r,m} = precompute_route(sc1, cfgV, r, 11000 + 200*vi + 20*r + m);
        end
    end
    for a = 1:nA
        idx = 0;
        for r = 1:sc1.nR
            for m = 1:cfgV.nMC
                idx = idx + 1;
                Kuse = 16;
                if strcmp(algs{a,1},'A3'), Kuse = 4; end % A3=80ms; CTT=16 actual timestamps are saved in metadata
                res = simulate_route_improved(geos{r,m}, sc1, cfgV, phy, algs{a,1}, Kuse, algs{a,2});
                E1.out2(a,vi) = E1.out2(a,vi) + res.berOut2/nRuns;
                E1.ber(a,vi)  = E1.ber(a,vi)  + res.meanBER/nRuns;
                E1.thr(a,vi)  = E1.thr(a,vi)  + res.thr/nRuns;
                E1.rate(a,vi) = E1.rate(a,vi) + res.rate/nRuns;
                E1.pairBER(a,idx,vi) = res.meanBER;
                E1.pairThr(a,idx,vi) = res.thr;
            end
        end
    end
    fprintf('  v = %2d m/s (%5.1f km/h) done (%.1fs) | Prob BER=%.2e vs CR-LBS BER=%.2e\n', ...
        speeds(vi), speeds(vi)*3.6, toc(t0), E1.ber(3,vi), E1.ber(5,vi));
end

%% ========================================================================
%  EXP 2: Street-Canyon Dynamic Blockage (20 dB) + 2.5x Radar Noise (CTT=0..32)
% =========================================================================
Ks = cfgBase.TTTlist; nK = numel(Ks);
fprintf('[Exp 2/3] Street-Canyon Dynamic Blockage + 2.5x Radar Noise (%d runs/pt)...\n', nRuns);
geos2 = cell(sc1.nR, cfgBase.nMC);
for r = 1:sc1.nR
    for m = 1:cfgBase.nMC
        g0 = precompute_route(sc1, cfgBase, r, 21000 + 20*r + m);
        geos2{r,m} = apply_dynamic_blockage(g0, 22000 + 20*r + m, 20, 2.5);
    end
end

E2.out2 = zeros(nA, nK); E2.ber = zeros(nA, nK); E2.thr = zeros(nA, nK); E2.rate = zeros(nA, nK);
E2.pairBER = zeros(nA, nRuns, nK); E2.pairOut = zeros(nA, nRuns, nK);
for a = 1:nA
    for ki = 1:nK
        idx = 0;
        for r = 1:sc1.nR
            for m = 1:cfgBase.nMC
                idx = idx + 1;
                res = simulate_route_improved(geos2{r,m}, sc1, cfgBase, phy, algs{a,1}, Ks(ki), algs{a,2});
                E2.out2(a,ki) = E2.out2(a,ki) + res.berOut2/nRuns;
                E2.ber(a,ki)  = E2.ber(a,ki)  + res.meanBER/nRuns;
                E2.thr(a,ki)  = E2.thr(a,ki)  + res.thr/nRuns;
                E2.rate(a,ki) = E2.rate(a,ki) + res.rate/nRuns;
                E2.pairBER(a,idx,ki) = res.meanBER;
                E2.pairOut(a,idx,ki) = res.berOut2;
            end
        end
    end
    fprintf('  Finished %-20s | K=16 Outage=%.2f%% BER=%.2e Thr=%.1f Mbps\n', ...
        labels{a}, 100*E2.out2(a,5), E2.ber(a,5), E2.thr(a,5));
end

%% ========================================================================
%  EXP 3: Real Bao'an OSM (35 GHz Raytrace) High-Speed + Blockage (v=22 m/s)
% =========================================================================
cfgOSM = cfgBase; cfgOSM.speed = 22; cfgOSM.blockLen = 165;
scOSM  = build_osm_scenario(cfgOSM);
rtCache = fullfile(root, 'results_osm', 'osm_raytrace_cache.mat');
Srt = load(rtCache); rt = Srt.rt;

fprintf('[Exp 3/3] Real Bao''an OSM (35 GHz Raytrace) v=22 m/s + Blockage (%d runs/pt)...\n', nRuns);
geos3 = cell(scOSM.nR, cfgOSM.nMC);
for r = 1:scOSM.nR
    for m = 1:cfgOSM.nMC
        g0 = precompute_route_osm(scOSM, rt, cfgOSM, r, 31000 + 20*r + m);
        geos3{r,m} = apply_dynamic_blockage(g0, 32000 + 20*r + m, 20, 2.5);
    end
end

E3.out2 = zeros(nA, nK); E3.ber = zeros(nA, nK); E3.thr = zeros(nA, nK); E3.rate = zeros(nA, nK);
E3.pairBER = zeros(nA, nRuns, nK); E3.pairOut = zeros(nA, nRuns, nK);
for a = 1:nA
    for ki = 1:nK
        idx = 0;
        for r = 1:scOSM.nR
            for m = 1:cfgOSM.nMC
                idx = idx + 1;
                res = simulate_route_improved(geos3{r,m}, scOSM, cfgOSM, phy, algs{a,1}, Ks(ki), algs{a,2});
                E3.out2(a,ki) = E3.out2(a,ki) + res.berOut2/nRuns;
                E3.ber(a,ki)  = E3.ber(a,ki)  + res.meanBER/nRuns;
                E3.thr(a,ki)  = E3.thr(a,ki)  + res.thr/nRuns;
                E3.rate(a,ki) = E3.rate(a,ki) + res.rate/nRuns;
                E3.pairBER(a,idx,ki) = res.meanBER;
                E3.pairOut(a,idx,ki) = res.berOut2;
            end
        end
    end
    fprintf('  Finished %-20s | K=16 Outage=%.2f%% BER=%.2e Thr=%.1f Mbps\n', ...
        labels{a}, 100*E3.out2(a,5), E3.ber(a,5), E3.thr(a,5));
end

%% ========================================================================
%  Statistical Summary (Paired Bootstrap 95% CI: CR-LBS vs ISAC-Prob)
% =========================================================================
fprintf('\n================ PAIRED STATISTICAL SUMMARY (CR-LBS vs ISAC-Prob) ================\n');
printPaired('Exp1 High-Speed (v=24m/s, CTT=16)', E1.pairBER(3,:,5), E1.pairBER(5,:,5), E1.pairThr(3,:,5), E1.pairThr(5,:,5));
printPaired('Exp2 Canyon Blockage (CTT=16)',     E2.pairBER(3,:,5), E2.pairBER(5,:,5), 100*(1-E2.pairOut(3,:,5)), 100*(1-E2.pairOut(5,:,5)));
printPaired('Exp3 Bao''an OSM Stress (CTT=16)',  E3.pairBER(3,:,5), E3.pairBER(5,:,5), 100*(1-E3.pairOut(3,:,5)), 100*(1-E3.pairOut(5,:,5)));
fprintf('==================================================================================\n');

%% ========================================================================
%  Export Plots & CSV Tables
% =========================================================================
plot_exp1(speeds*3.6, E1, labels, fullfile(outDir, 'imp_fig1_speed_sweep.png'));
plot_exp_k(Ks, E2, labels, 'Exp 2: Street-Canyon Dynamic Blockage (20 dB) + 2.5\times Radar Noise', ...
    fullfile(outDir, 'imp_fig2_canyon_stress.png'));
plot_exp_k(Ks, E3, labels, 'Exp 3: Real Bao''an OSM (35 GHz Raytrace, 79 km/h + Dynamic Blockage)', ...
    fullfile(outDir, 'imp_fig3_baoan_osm_stress.png'));
plot_ablation_ci(E1, E2, E3, labels, fullfile(outDir, 'imp_fig4_ablation_ci.png'));

colK = compose("K_%d", Ks);
writetable(array2table(E2.ber, 'RowNames', labels, 'VariableNames', colK), fullfile(outDir, 'exp2_ber.csv'), 'WriteRowNames', true);
writetable(array2table(E3.ber, 'RowNames', labels, 'VariableNames', colK), fullfile(outDir, 'exp3_osm_ber.csv'), 'WriteRowNames', true);
metadata=reproduction_metadata(cfgBase);
save(fullfile(outDir, 'imp_all_results.mat'), 'speeds', 'Ks', 'labels', 'E1', 'E2', 'E3','cfgBase','cfgOSM','metadata');
fprintf('Saved all improvement figures & tables to %s\n', outDir);

% =========================================================================
function printPaired(tag, berBase, berNew, m2Base, m2New)
dBER = berNew - berBase;
rng(42);
B = 2000; N = numel(dBER);
boot = mean(dBER(randi(N, B, N)), 2);
ci = prctile(boot, [2.5 97.5]);
wins = sum(dBER < -1e-7); losses = sum(dBER > 1e-7);
fprintf('%-34s: BER %.2e -> %.2e (diff %.2e, 95%% CI [%.2e, %.2e], W/L=%d/%d) | Metric2 %.2f -> %.2f\n', ...
    tag, mean(berBase), mean(berNew), mean(dBER), ci(1), ci(2), wins, losses, mean(m2Base), mean(m2New));
end

function st = st5()
st.col = [0.45 0.50 0.56; 0.85 0.33 0.10; 0.00 0.45 0.74; 0.58 0.28 0.78; 0.08 0.65 0.22];
st.mk  = {'s', '^', 'o', 'd', 'p'};
st.ls  = {':', '-.', '--', '-.', '-'};
st.lw  = [1.5 1.7 1.9 1.8 2.4];
end

function plot_exp1(vKmh, E1, labels, fn)
f = figure('Visible','off','Position',[50 50 1160 390],'Color','w');
st = st5();
subplot(1,3,1); hold on; grid on; box on;
for a = 1:5
    plot(vKmh, 100*E1.out2(a,:), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
xlabel('Vehicle Speed (km/h)'); ylabel('Outage Probability BER > 10^{-2} (%)');
title('(a) High-BER Outage vs Speed'); legend(labels, 'Location','northwest', 'FontSize',8);

subplot(1,3,2); hold on; grid on; box on;
for a = 1:5
    semilogy(vKmh, max(E1.ber(a,:), 1e-6), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
set(gca, 'YScale', 'log'); ylim([1e-6 2e-1]);
xlabel('Vehicle Speed (km/h)'); ylabel('Average BER (log scale)');
title('(b) Average BER vs Speed');

subplot(1,3,3); hold on; grid on; box on;
for a = 1:5
    plot(vKmh, E1.thr(a,:), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
xlabel('Vehicle Speed (km/h)'); ylabel('Average Throughput (Mbps)');
title('(c) System Throughput vs Speed');
sgtitle('Exp 1: Mobility Scalability (29–101 km/h, CTT=16 / TTT=4, distinct observation schedules)');
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_exp_k(Ks, E, labels, mainTitle, fn)
f = figure('Visible','off','Position',[50 50 1160 390],'Color','w');
st = st5(); x = 1:numel(Ks);
subplot(1,3,1); hold on; grid on; box on;
for a = 1:5
    plot(x, 100*E.out2(a,:), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
set(gca,'XTick',x,'XTickLabel',string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)'); ylabel('Outage Probability BER > 10^{-2} (%)');
title('(a) High-BER Outage'); legend(labels, 'Location','northwest', 'FontSize',8);

subplot(1,3,2); hold on; grid on; box on;
for a = 1:5
    semilogy(x, max(E.ber(a,:), 1e-6), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
set(gca,'XTick',x,'XTickLabel',string(Ks),'YScale','log');
xlabel('TTT (\times 20 ms) / CTT (counts)'); ylabel('Average BER (log scale)');
title('(b) Average BER');

subplot(1,3,3); hold on; grid on; box on;
for a = 1:5
    plot(x, E.thr(a,:), st.ls{a}, 'Color',st.col(a,:), 'Marker',st.mk{a}, ...
        'MarkerFaceColor',st.col(a,:), 'LineWidth',st.lw(a), 'MarkerSize',6.5);
end
set(gca,'XTick',x,'XTickLabel',string(Ks));
xlabel('TTT (\times 20 ms) / CTT (counts)'); ylabel('Average Throughput (Mbps)');
title('(c) System Throughput');
sgtitle(mainTitle);
exportgraphics(f, fn, 'Resolution', 180); close(f);
end

function plot_ablation_ci(E1, E2, E3, labels, fn)
% Compare ISAC-Dist (2), ISAC-Prob (3), Prob+CS (4), CR-LBS (5) at K=16 across all 3 suites
f = figure('Visible','off','Position',[70 70 980 410],'Color','w');
sel = [2 3 4 5];
subLabels = labels(sel);
% Outage (%) matrices: Nruns x 4
O1 = 100 * squeeze(E1.pairBER(sel,:,5) > 1e-2).'; % route-level high-BER indicator or use mean BER
B1 = 1e3 * squeeze(E1.pairBER(sel,:,5));          % x10^-3 BER, Exp 1 (v=24 m/s, CTT=16)
B2 = 1e3 * squeeze(E2.pairBER(sel,:,5));          % x10^-3 BER, Exp 2 (Canyon Blockage, CTT=16)
B3 = 1e3 * squeeze(E3.pairBER(sel,:,5));          % x10^-3 BER, Exp 3 (Bao'an OSM Stress, CTT=16)
%#ok<NASGU>
datasets = {B1, B2, B3};
tits = {'Exp 1: High-Speed (86 km/h)', 'Exp 2: Canyon + Dynamic Blockage', 'Exp 3: Real Bao''an OSM Stress'};
cols = [0.85 0.33 0.10; 0.00 0.45 0.74; 0.58 0.28 0.78; 0.08 0.65 0.22];

for d = 1:3
    subplot(1,3,d); hold on; grid on; box on;
    X = datasets{d};                       % 4 x Nruns
    mu = mean(X, 2);
    se = 1.96 * std(X, 0, 2) / sqrt(size(X,2));
    b = bar(1:4, mu, 0.62);
    b.FaceColor = 'flat'; b.CData = cols;
    errorbar(1:4, mu, se, 'k.', 'LineWidth', 1.3, 'CapSize', 8);
    set(gca, 'XTick', 1:4, 'XTickLabel', {'Dist','Prob','Prob+CS','CR-LBS'}, 'XTickLabelRotation', 18);
    ylabel('Average BER (\times 10^{-3})');
    title(tits{d});
end
sgtitle(sprintf('Ablation and conditional 95%% intervals at CTT=16 (%d paired runs)',size(B1,2)));
exportgraphics(f, fn, 'Resolution', 180); close(f);
end
