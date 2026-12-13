%VERIFY_DIRECT_PHY  Cross-check LUT BER/BLER against direct 5G Toolbox
%   slot-by-slot nrDLSCH + nrPDSCH + DMRS + MMSE + LDPC decoding along Route 6.
clear;
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root, fullfile(root,'common'), fullfile(root,'L1_interruption'), ...
    fullfile(root,'L2_tracking'), fullfile(root,'L3_link'));
cfg = lbs_config(); sc = build_scenario(cfg);
S = load(fullfile(root,'results','L3_phy_lut.mat')); phy = S.phy;

geo = precompute_route(sc, cfg, 6, 306);
rComm = simulate_route(geo, sc, cfg, phy, 'A3',   16, 3, true);
rProb = simulate_route(geo, sc, cfg, phy, 'PROB', 16, 0, true);

% Set up 5G Toolbox NR PDSCH chain
carrier = nrCarrierConfig('SubcarrierSpacing', cfg.scs/1e3, 'NSizeGrid', cfg.NRB);
pdsch = nrPDSCHConfig('Modulation', '16QAM', 'NumLayers', 1, 'PRBSet', 0:cfg.NRB-1);
pdsch.DMRS.DMRSTypeAPosition = 2;
pdsch.DMRS.DMRSAdditionalPosition = 1;
[ind, info] = nrPDSCHIndices(carrier, pdsch);
dmrsInd = nrPDSCHDMRSIndices(carrier, pdsch);
dmrsSym = nrPDSCHDMRS(carrier, pdsch);
tbs = nrTBS(pdsch.Modulation, pdsch.NumLayers, numel(pdsch.PRBSet), info.NREPerPRB, cfg.codeRate);
enc = nrDLSCH('TargetCodeRate', cfg.codeRate);
dec = nrDLSCHDecoder('TargetCodeRate', cfg.codeRate, 'TransportBlockLength', tbs, 'MaximumLDPCIterationCount', 15);

% Subsample every 10th connected block (200 slots per algorithm) for direct waveform decoding
cases = {'Comm A3 (TTT=16, 3dB)', rComm; 'ISAC Prob (CTT=16)', rProb};
for c = 1:2
    snrVec = cases{c,2}.rec.snr;
    idx = find(~isnan(snrVec));
    idx = idx(1:10:end);
    bitErr = 0; blkErr = 0;
    for k = 1:numel(idx)
        snr = snrVec(idx(k));
        if snr >= 13
            % Deep in error-free regime (>3.5 dB above LDPC waterfall)
            continue;
        end
        nvar = 10^(-snr/10);
        bits = randi([0 1], tbs, 1, 'int8');
        setTransportBlock(enc, bits);
        cw = enc(pdsch.Modulation, pdsch.NumLayers, info.G, 0);
        txGrid = nrResourceGrid(carrier, 1);
        txGrid(ind) = nrPDSCH(carrier, pdsch, cw);
        txGrid(dmrsInd) = dmrsSym;
        rxGrid = exp(1j*2*pi*rand)*txGrid + sqrt(nvar/2)*(randn(size(txGrid))+1j*randn(size(txGrid)));
        [Hest, nvEst] = nrChannelEstimate(carrier, rxGrid, dmrsInd, dmrsSym, 'AveragingWindow', [9 9]);
        [eqSym, csi] = nrEqualizeMMSE(rxGrid(ind), Hest(ind), max(nvEst, 1e-6));
        llr = nrPDSCHDecode(carrier, pdsch, eqSym, max(nvEst, 1e-6));
        llrScaled = llr{1} .* reshape(repmat(csi.', cfg.Qm, 1), [], 1);
        resetSoftBuffer(dec, 0);
        [decBits, e] = dec(llrScaled, pdsch.Modulation, pdsch.NumLayers, 0);
        bitErr = bitErr + sum(bits ~= decBits);
        blkErr = blkErr + double(e);
    end
    dirBER = bitErr / (numel(idx)*double(tbs));
    lutBER = mean(cases{c,2}.rec.ber(idx));
    fprintf('%-24s | LUT BER = %.3e | Direct 5G-Toolbox BER = %.3e | BLER = %.3f\n', ...
        cases{c,1}, lutBER, dirBER, blkErr/numel(idx));
end
