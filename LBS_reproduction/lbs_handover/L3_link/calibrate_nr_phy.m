function phy = calibrate_nr_phy(cfg, outFile)
%CALIBRATE_NR_PHY  Build exact 5G Toolbox PHY link table (SNR -> BER, BLER)
%   for the paper's NR PDSCH configuration (Table II & Sec. III-A):
%     - SCS = 120 kHz, N_RB = 208, 16QAM (Q_M = 4)
%     - DMRS Mapping Type A, DMRSAdditionalPosition = 1
%     - LDPC + CRC via nrDLSCH / nrDLSCHDecoder, TargetCodeRate = 0.658
%     - Practical DMRS channel estimation + MMSE equalisation

carrier = nrCarrierConfig('SubcarrierSpacing', cfg.scs/1e3, 'NSizeGrid', cfg.NRB);
pdsch = nrPDSCHConfig('Modulation', '16QAM', 'NumLayers', 1, 'PRBSet', 0:cfg.NRB-1);
pdsch.DMRS.DMRSTypeAPosition = 2;
pdsch.DMRS.DMRSAdditionalPosition = 1;

[ind, info] = nrPDSCHIndices(carrier, pdsch);
dmrsInd = nrPDSCHDMRSIndices(carrier, pdsch);
dmrsSym = nrPDSCHDMRS(carrier, pdsch);
tbs = nrTBS(pdsch.Modulation, pdsch.NumLayers, numel(pdsch.PRBSet), info.NREPerPRB, cfg.codeRate);

snrGrid = (-2:0.5:16)';
nSNR = numel(snrGrid);
ber  = zeros(nSNR, 1);
bler = zeros(nSNR, 1);
rawBer = zeros(nSNR, 1);
nTrials = 40;

tStart = tic;
for si = 1:nSNR
    snr = snrGrid(si);
    nvar = 10^(-snr/10);
    enc = nrDLSCH('TargetCodeRate', cfg.codeRate);
    dec = nrDLSCHDecoder('TargetCodeRate', cfg.codeRate, ...
        'TransportBlockLength', tbs, 'MaximumLDPCIterationCount', 15);
    rng(1000 + si);
    bitErr = 0; blkErrCnt = 0; rawErr = 0;
    for k = 1:nTrials
        bits = randi([0 1], tbs, 1, 'int8');
        setTransportBlock(enc, bits);
        cw = enc(pdsch.Modulation, pdsch.NumLayers, info.G, 0);
        txGrid = nrResourceGrid(carrier, 1);
        txGrid(ind) = nrPDSCH(carrier, pdsch, cw);
        txGrid(dmrsInd) = dmrsSym;

        % Flat / sub-CP mild multipath within cyclic prefix (Eq. 1 model)
        ph = exp(1j*2*pi*rand);
        rxGrid = ph * txGrid + sqrt(nvar/2)*(randn(size(txGrid)) + 1j*randn(size(txGrid)));

        [Hest, nvEst] = nrChannelEstimate(carrier, rxGrid, dmrsInd, dmrsSym, 'AveragingWindow', [9 9]);
        [eqSym, csi] = nrEqualizeMMSE(rxGrid(ind), Hest(ind), max(nvEst, 1e-6));
        llr = nrPDSCHDecode(carrier, pdsch, eqSym, max(nvEst, 1e-6));
        rawBits = int8(llr{1} < 0);
        rawErr = rawErr + sum(rawBits ~= cw);

        llrScaled = llr{1} .* reshape(repmat(csi.', cfg.Qm, 1), [], 1);
        resetSoftBuffer(dec, 0);
        [decBits, blkErr] = dec(llrScaled, pdsch.Modulation, pdsch.NumLayers, 0);
        bitErr = bitErr + sum(bits ~= decBits);
        blkErrCnt = blkErrCnt + double(blkErr);
    end
    ber(si) = bitErr / (nTrials * tbs);
    bler(si) = blkErrCnt / nTrials;
    rawBer(si) = rawErr / (nTrials * double(info.G));
end

phy.snr_dB = snrGrid;
phy.ber    = ber;
phy.bler   = bler;
phy.rawBer = rawBer;
phy.tbs    = double(tbs);
phy.G      = double(info.G);
phy.elapsed = toc(tStart);
if nargin >= 2 && ~isempty(outFile)
    save(outFile, 'phy');
end
end
