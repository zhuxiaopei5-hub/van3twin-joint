function result=calibrate_throughput_phy(cfg,groups,nSymbols,snrs,nTrials,seedBase,reserveSSB)
%CALIBRATE_THROUGHPUT_PHY Actual NR coding/CRC for each allocation, no LUT scaling.
if nargin<7,reserveSSB=false;end
[carrier,pdsch,meta]=throughput_pdsch(cfg,groups,nSymbols,reserveSSB);
[ind,info]=nrPDSCHIndices(carrier,pdsch);di=nrPDSCHDMRSIndices(carrier,pdsch);
ds=nrPDSCHDMRS(carrier,pdsch);nSNR=numel(snrs);
blockBER=zeros(nTrials,nSNR);blockErrors=false(nTrials,nSNR);
rawBER=zeros(nTrials,nSNR);ofdmError=NaN;timer=tic;
for si=1:nSNR
 rng(seedBase+10000*groups+100*nSymbols+si,'twister');
 enc=nrDLSCH('TargetCodeRate',cfg.codeRate);
 dec=nrDLSCHDecoder('TargetCodeRate',cfg.codeRate,'TransportBlockLength',meta.tbs, ...
  'MaximumLDPCIterationCount',cfg.throughputAudit.decoderIterations);
 nvar=10^(-snrs(si)/10);
 for trial=1:nTrials
  bits=randi([0 1],meta.tbs,1,'int8');setTransportBlock(enc,bits);
  cw=enc(pdsch.Modulation,pdsch.NumLayers,info.G,0);grid=nrResourceGrid(carrier,1);
  grid(ind)=nrPDSCH(carrier,pdsch,cw);grid(di)=ds;
  phase=exp(1j*2*pi*rand);
  if si==1 && trial==1
   wave=nrOFDMModulate(carrier,grid,'Windowing',0);
   back=nrOFDMDemodulate(carrier,phase*wave);
   ofdmError=norm(back-phase*grid,'fro')/norm(grid,'fro');assert(ofdmError<1e-10);
  end
  rx=phase*grid+sqrt(nvar/2)*(randn(size(grid))+1j*randn(size(grid)));
  [H,nv]=nrChannelEstimate(carrier,rx,di,ds,'AveragingWindow',[9 9]);
  [eq,csi]=nrEqualizeMMSE(rx(ind),H(ind),max(nv,1e-6));
  llr=nrPDSCHDecode(carrier,pdsch,eq,max(nv,1e-6));
  rawBER(trial,si)=mean(int8(llr{1}<0)~=cw);
  scaled=llr{1}.*reshape(repmat(csi.',cfg.Qm,1),[],1);
  resetSoftBuffer(dec,0);[decoded,failed]=dec(scaled,pdsch.Modulation,1,0);
  blockBER(trial,si)=mean(bits~=decoded);blockErrors(trial,si)=logical(failed);
 end
 fprintf('THROUGHPUT_PHY groups=%d symbols=%d SNR=%.1f trials=%d BER=%.5g BLER=%.3f elapsed=%.1fs\n', ...
  groups,nSymbols,snrs(si),nTrials,mean(blockBER(:,si)),mean(blockErrors(:,si)),toc(timer));
end
phy=meta;phy.snr_dB=snrs(:);phy.ber=mean(blockBER,1)';phy.bler=mean(blockErrors,1)';phy.rawBer=mean(rawBER,1)';
result=struct('phy',phy,'blockBER',blockBER,'blockErrors',blockErrors,'rawBlockBER',rawBER, ...
 'snrs',snrs(:),'nTrials',nTrials,'seedBase',seedBase,'ofdmRoundtripError',ofdmError,'elapsedSeconds',toc(timer));
end
