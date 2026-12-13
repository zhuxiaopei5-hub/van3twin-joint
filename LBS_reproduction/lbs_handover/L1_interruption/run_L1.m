%RUN_L1  Monte-Carlo of HO interruption time: classic NR vs sensing-assisted.
%   Paper target (Sec. V-A, Fig. 7 inset): ~43 ms (comm-only) vs ~20 ms (ISAC).
clear; close all;
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'L1_interruption'));
cfg = lbs_config();
rng(cfg.seed);
outDir = fullfile(root,'results'); if ~exist(outDir,'dir'), mkdir(outDir); end

N = 1e5;
modes = {'comm','isac'};
names = {'RRC','SSB','proc','PRACH','msgB','RRCcomplete'};
res = struct();
for m = 1:2
    T = zeros(N,1); B = zeros(N,numel(names));
    for n = 1:N
        [T(n), p] = interruption_model(modes{m}, cfg);
        B(n,:) = cellfun(@(f) p.(f), names);
    end
    res.(modes{m}).T = T; res.(modes{m}).B = B;
    fprintf('%-5s: mean %.1f ms | median %.1f ms | 95%% %.1f ms | max %.1f ms\n', ...
        modes{m}, 1e3*mean(T), 1e3*median(T), 1e3*prctile(T,95), 1e3*max(T));
    c = [names; num2cell(1e3*mean(B,1))];
    fprintf('       breakdown (ms): '); fprintf('%s=%.2f  ', c{:}); fprintf('\n');
end
fprintf('Reduction of mean interruption: %.1f %%\n', ...
    100*(1 - mean(res.isac.T)/mean(res.comm.T)));

% PRACH-period sensitivity (paper only says "10 to 40 ms")
fprintf('\nSensitivity to PRACH periodicity (comm-only):\n');
for P = [10 20 40 80]*1e-3
    c = cfg; c.PRACHperiods = P; T = zeros(2e4,1);
    for n = 1:numel(T), T(n) = interruption_model('comm', c); end
    fprintf('  P = %3d ms -> mean %.1f ms\n', round(P*1e3), 1e3*mean(T));
end

% ---- figures ----
f = figure('Visible','off','Position',[100 100 900 380]);
subplot(1,2,1); hold on; grid on;
edges = 0:1:110;
histogram(1e3*res.comm.T, edges, 'Normalization','probability');
histogram(1e3*res.isac.T, edges, 'Normalization','probability');
xline(1e3*mean(res.comm.T),'--b', sprintf('%.1f ms',1e3*mean(res.comm.T)));
xline(1e3*mean(res.isac.T),'--r', sprintf('%.1f ms',1e3*mean(res.isac.T)));
xlabel('Interruption time (ms)'); ylabel('Probability');
legend('Comm-only','Sensing-assisted'); title('L1: HO interruption time');
subplot(1,2,2);
bar(categorical({'Comm-only','Sensing-assisted'}), 1e3*[mean(res.comm.B,1); mean(res.isac.B,1)], 'stacked');
ylabel('Mean time (ms)'); legend(names,'Location','northeast'); grid on;
title('Breakdown');
exportgraphics(f, fullfile(outDir,'L1_interruption.png'), 'Resolution',150);
save(fullfile(outDir,'L1_results.mat'),'res','names','cfg');
fprintf('Saved results/L1_interruption.png\n');
