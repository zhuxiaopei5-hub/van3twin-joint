function [carrier,pdsch,meta]=throughput_pdsch(cfg,groups,nSymbols,reserveSSB)
%THROUGHPUT_PDSCH Fully specify every PHY property relevant to this audit.
if nargin<4,reserveSSB=false;end
assert(ismember(groups,[1 2]) && ismember(nSymbols,[6 10 14]));
carrier=nrCarrierConfig('SubcarrierSpacing',cfg.scs/1e3,'NSizeGrid',cfg.NRB, ...
 'CyclicPrefix','normal','NCellID',1,'NSlot',0);
pdsch=nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:cfg.NRB-1, ...
 'SymbolAllocation',[0 nSymbols],'MappingType','A','RNTI',1);
pdsch.DMRS.DMRSTypeAPosition=2;pdsch.DMRS.DMRSAdditionalPosition=1;
pdsch.DMRS.DMRSConfigurationType=1;pdsch.DMRS.DMRSLength=1;
pdsch.DMRS.DMRSPortSet=0;pdsch.DMRS.NumCDMGroupsWithoutData=groups;
if reserveSSB
 assert(nSymbols==14);
 pdsch.ReservedPRB={nrPDSCHReservedConfig('PRBSet',94:113,'SymbolSet',4:7,'Period',1)};
end
[ind,info]=nrPDSCHIndices(carrier,pdsch);di=nrPDSCHDMRSIndices(carrier,pdsch);
[~,symbols]=ind2sub([12*cfg.NRB 14],double(di));
oi=nrOFDMInfo(carrier);lengths=double(oi.SymbolLengths(:));
assert(mod(numel(lengths),14)==0);lengths=reshape(lengths,14,[]);
% The existing event engine uses nominal 0.125ms slot boundaries. Preserve
% that clock, with CP-aware intra-slot fractions for the shorter PDSCH.
lengths=repmat(lengths,1,ceil(160/size(lengths,2)));lengths=lengths(:,1:160);
fraction=sum(lengths(1:nSymbols,:),1)./sum(lengths,1);
tbs=double(nrTBS('16QAM',1,cfg.NRB,info.NREPerPRB,cfg.codeRate));
meta=struct('cdmGroups',groups,'dmrsConfigurationType',1,'dmrsLength',1, ...
 'dmrsAdditionalPosition',1,'mappingType','A','typeAPosition',2,'dlSymbols',nSymbols, ...
 'NREPerPRB',double(info.NREPerPRB),'dataRE',numel(ind),'dmrsRE',numel(di), ...
 'dmrsSymbols',unique(symbols(:))'-1,'G',double(info.G),'tbs',tbs, ...
 'targetCodeRate',cfg.codeRate,'allocatedSymbolFractionBySlot',fraction, ...
 'timingScope','CP-aware within nominal fixed-duration slots; old event clock unchanged', ...
 'ssbReserved',reserveSSB,'reservedRE',double(reserveSSB)*20*12*4, ...
 'actualDataREPerPRB',double(numel(ind))/cfg.NRB);
% nrPDSCHIndices.NREPerPRB deliberately excludes reserved resources. Keep
% the standard TBS at the configured MCS; rate matching uses the reduced G.
% Recalibrating BLER models that increased effective coding rate explicitly.
if reserveSSB
 [~,symbol]=ind2sub([12*cfg.NRB 14],double(ind));
 rb=mod(double(ind)-1,12*cfg.NRB);rb=floor(rb/12);
 assert(~any(rb>=94 & rb<=113 & symbol>=5 & symbol<=8));
end
end
