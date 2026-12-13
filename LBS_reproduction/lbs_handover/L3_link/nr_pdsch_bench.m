%NR_PDSCH_BENCH  Verify 5G Toolbox PDSCH + DMRS (Type A, addPos=1) + LDPC + CRC
%   with Table II parameters and measure execution speed + BER vs SNR curve.
carrier = nrCarrierConfig('SubcarrierSpacing',120,'NSizeGrid',208);
pdsch = nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:207);
pdsch.DMRS.DMRSTypeAPosition = 2;
pdsch.DMRS.DMRSAdditionalPosition = 1;

[ind, info] = nrPDSCHIndices(carrier, pdsch);
dmrsInd = nrPDSCHDMRSIndices(carrier, pdsch);
dmrsSym = nrPDSCHDMRS(carrier, pdsch);
tbs = nrTBS(pdsch.Modulation, pdsch.NumLayers, numel(pdsch.PRBSet), info.NREPerPRB, 0.658);

enc = nrDLSCH('TargetCodeRate', 0.658);
dec = nrDLSCHDecoder('TargetCodeRate', 0.658, 'TransportBlockLength', tbs, 'MaximumLDPCIterationCount', 12);

snrs = 4:1:16;
ber  = zeros(size(snrs)); bler = zeros(size(snrs));
nSlot = 30;
tic;
for si = 1:numel(snrs)
    snr = snrs(si); nvar = 10^(-snr/10);
    nErr = 0; nBlk = 0;
    for k = 1:nSlot
        bits = randi([0 1], tbs, 1, 'int8');
        setTransportBlock(enc, bits);
        cw = enc(pdsch.Modulation, pdsch.NumLayers, info.G, 0);
        txGrid = nrResourceGrid(carrier, 1);
        txGrid(ind) = nrPDSCH(carrier, pdsch, cw);
        txGrid(dmrsInd) = dmrsSym;
        % 4-tap multipath (1 LoS + 3 NLoS) in frequency domain across subcarriers
        K = size(txGrid,1);
        tau = [0; 30e-9; 80e-9; 150e-9];
        g = [sqrt(0.8); sqrt(0.2/3)*(randn(3,1)+1j*randn(3,1))/sqrt(2)];
        f = (0:K-1)' * carrier.SubcarrierSpacing;
        Hf = sum(g.' .* exp(-1j*2*pi*f*tau.'), 2);
        rxGrid = Hf .* txGrid + sqrt(nvar/2)*(randn(size(txGrid))+1j*randn(size(txGrid)));
        [Hest, nvEst] = nrChannelEstimate(carrier, rxGrid, dmrsInd, dmrsSym);
        [eqSym, csi] = nrEqualizeMMSE(rxGrid(ind), Hest(ind), nvEst);
        llr = nrPDSCHDecode(carrier, pdsch, eqSym, nvEst);
        llr{1} = llr{1} .* reshape(repmat(csi.', 4, 1), [], 1);
        resetSoftBuffer(dec, 0);
        [decBits, blkErr] = dec(llr, pdsch.Modulation, pdsch.NumLayers, 0);
        nErr = nErr + sum(bits ~= decBits);
        nBlk = nBlk + double(blkErr);
    end
    ber(si) = nErr/(nSlot*tbs); bler(si) = nBlk/nSlot;
    fprintf('SNR=%2d dB: BER=%.3e  BLER=%.3f\n', snr, ber(si), bler(si));
end
fprintf('Total time for %d slots: %.2f s (%.1f ms/slot), TBS=%d bits\n', ...
    numel(snrs)*nSlot, toc, 1e3*toc/(numel(snrs)*nSlot), tbs);
