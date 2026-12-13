%VERIFY_PAPER_PHY Direct decoding check under the paper's flat-slot channel.
% Every scheduled trial is decoded, including high-SNR trials. Confidence
% intervals use whole transport blocks, rather than independent-bit fiction.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'common'));
cfg=paper_repro_config();S=load(fullfile(root,'results','L3_phy_lut.mat'));phy=S.phy;
carrier=nrCarrierConfig('SubcarrierSpacing',cfg.scs/1e3,'NSizeGrid',cfg.NRB);
pdsch=nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:cfg.NRB-1);
pdsch.DMRS.DMRSTypeAPosition=2;pdsch.DMRS.DMRSAdditionalPosition=1;
[ind,info]=nrPDSCHIndices(carrier,pdsch);dmrsInd=nrPDSCHDMRSIndices(carrier,pdsch);dmrs=nrPDSCHDMRS(carrier,pdsch);
tbs=nrTBS(pdsch.Modulation,pdsch.NumLayers,numel(pdsch.PRBSet),info.NREPerPRB,cfg.codeRate);
assert(double(tbs)==phy.tbs && double(info.G)==phy.G,'LUT configuration differs from direct decoder');
enc=nrDLSCH('TargetCodeRate',cfg.codeRate);
dec=nrDLSCHDecoder('TargetCodeRate',cfg.codeRate,'TransportBlockLength',tbs,'MaximumLDPCIterationCount',15);
snrs=[8 9 9.5 10 11 13];nTrials=80;rows=struct([]);blockBER=zeros(nTrials,numel(snrs));blockErrors=false(nTrials,numel(snrs));
ofdmError=NaN;timer=tic;
for si=1:numel(snrs)
 rng(62000+si);snr=snrs(si);nvar=10^(-snr/10);
 for trial=1:nTrials
  bits=randi([0 1],tbs,1,'int8');setTransportBlock(enc,bits);cw=enc(pdsch.Modulation,pdsch.NumLayers,info.G,0);
  grid=nrResourceGrid(carrier,1);grid(ind)=nrPDSCH(carrier,pdsch,cw);grid(dmrsInd)=dmrs;
  phase=exp(1j*2*pi*rand);
  if si==1 && trial==1
   wave=nrOFDMModulate(carrier,grid,'Windowing',0);roundtrip=nrOFDMDemodulate(carrier,phase*wave);
   ofdmError=norm(roundtrip-phase*grid,'fro')/norm(grid,'fro');assert(ofdmError<1e-10,'Flat OFDM waveform differs from grid model');
  end
  rx=phase*grid+sqrt(nvar/2)*(randn(size(grid))+1j*randn(size(grid)));
  [H,nv]=nrChannelEstimate(carrier,rx,dmrsInd,dmrs,'AveragingWindow',[9 9]);
  [eq,csi]=nrEqualizeMMSE(rx(ind),H(ind),max(nv,1e-6));llr=nrPDSCHDecode(carrier,pdsch,eq,max(nv,1e-6));
  llr=llr{1}.*reshape(repmat(csi.',cfg.Qm,1),[],1);resetSoftBuffer(dec,0);
  [decoded,error]=dec(llr,pdsch.Modulation,pdsch.NumLayers,0);
  blockBER(trial,si)=sum(bits~=decoded)/double(tbs);blockErrors(trial,si)=logical(error);
 end
 count=sum(blockErrors(:,si));p=count/nTrials;z=1.95996398454005;den=1+z^2/nTrials;
 center=(p+z^2/(2*nTrials))/den;half=z*sqrt(p*(1-p)/nTrials+z^2/(4*nTrials^2))/den;
 stream=RandStream('mt19937ar','Seed',63000+si);boot=zeros(2000,1);
 for b=1:numel(boot),boot(b)=mean(blockBER(randi(stream,nTrials,nTrials,1),si));end
 boot=sort(boot);
 row=struct('snrDB',snr,'decodedBlocks',nTrials,'blockErrors',count,'BER',mean(blockBER(:,si)), ...
  'BLER',p,'blerWilsonLow',max(0,center-half),'blerWilsonHigh',min(1,center+half), ...
  'berBlockBootstrapLow',boot(50),'berBlockBootstrapHigh',boot(1950), ...
  'lutBER',interp1(phy.snr_dB,phy.ber,snr),'lutBLER',interp1(phy.snr_dB,phy.bler,snr));
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
 fprintf('Direct original-PHY check SNR %.1f: BER %.4g, BLER %.4g, %d decoded blocks (%.1fs)\n',snr,row.BER,p,nTrials,toc(timer));
end
T=struct2table(rows);metadata=reproduction_metadata(cfg);
metadata.scope='Independent direct grid-level NR decoding; noiseless flat-channel OFDM/grid equivalence; not delay-resolved ray waveform decoding';
metadata.nTrials=nTrials;metadata.seeds=62001:62006;metadata.lutTrialsPerSNR=40;
out=fullfile(root,'results_original_reference','direct_phy');if ~exist(out,'dir'),mkdir(out);end
writetable(T,fullfile(out,'comparison.csv'));save(fullfile(out,'verification.mat'),'T','ofdmError','metadata','blockBER','blockErrors');
disp(T);fprintf('ORIGINAL_DIRECT_PHY_COMPLETE: %d blocks decoded, flat OFDM relative error %.3g\n',nTrials*numel(snrs),ofdmError);
