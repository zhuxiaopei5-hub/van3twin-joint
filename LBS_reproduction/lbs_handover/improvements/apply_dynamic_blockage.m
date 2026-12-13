function geo = apply_dynamic_blockage(geo, seed, atten_dB, noiseScale, noiseMode)
%APPLY_DYNAMIC_BLOCKAGE  Inject realistic transient V2I truck/bus occlusions
%   on 2 random candidate gNBs (each lasting ~5 s) + degraded radar SNR.
if nargin < 5, noiseMode = 'matched'; end
assert(ismember(noiseMode, {'matched','mismatched'}), 'Unknown noise reporting mode');
rng(seed);
[NT, nG, nb] = size(geo.h_snr); %#ok<ASGLU>

% Pick 2 non-initial gNBs to experience temporary vehicle/bus occlusion windows
% during intersection transit intervals (~25%-85% of route duration)
candG = 2:nG;
perm  = candG(randperm(numel(candG), min(2, numel(candG))));
winLen = min(round(5.0 / 0.02), floor(nb*0.35));   % ~5 s occlusion window
for k = 1:numel(perm)
    g = perm(k);
    l0 = randi([max(1, round(0.12*nb)), max(2, nb - winLen)]);
    idx = l0 : min(nb, l0 + winLen - 1);
    % Smooth 5-block ramp into/out of occlusion (-atten_dB)
    env = ones(1, numel(idx)) * 10^(-atten_dB/20);
    geo.h_snr(:, g, idx) = geo.h_snr(:, g, idx) .* single(reshape(env, 1, 1, []));
    geo.snr_cb(g, idx)   = geo.snr_cb(g, idx) - atten_dB;
    geo.rsrp_cb(g, idx)  = geo.rsrp_cb(g, idx) - atten_dB;
    geo.los(g, idx)      = false;
end

% Degrade radar measurement SNR (e.g. heavy rain / multi-vehicle clutter)
geo.measNoise = noiseScale * geo.measNoise;

% Track the covariance that is actually reported to the filter.
if ~isfield(geo,'reportedNoiseScale'), geo.reportedNoiseScale=1; end
if strcmp(noiseMode,'matched')
    geo.reportedNoiseScale=geo.reportedNoiseScale*noiseScale;
end

end
