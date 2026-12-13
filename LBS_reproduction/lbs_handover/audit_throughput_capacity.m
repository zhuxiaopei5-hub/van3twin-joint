%AUDIT_THROUGHPUT_CAPACITY Enumerate unlisted settings without selecting a fit.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L3_link'));
cfg=throughput_audit_config();carrier=nrCarrierConfig('SubcarrierSpacing',120,'NSizeGrid',208);rows=struct([]);
for dtype=1:2,for groups=1:(dtype+1),for nsym=[4:12 14]
 p=nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:207,'SymbolAllocation',[0 nsym]);
 p.MappingType='A';p.DMRS.DMRSTypeAPosition=2;p.DMRS.DMRSAdditionalPosition=1;
 p.DMRS.DMRSConfigurationType=dtype;p.DMRS.DMRSLength=1;p.DMRS.DMRSPortSet=0;p.DMRS.NumCDMGroupsWithoutData=groups;
 [ind,info]=nrPDSCHIndices(carrier,p);di=nrPDSCHDMRSIndices(carrier,p);[~,dsym]=ind2sub([2496 14],double(di));
 row=struct('dmrsType',dtype,'cdmGroups',groups,'dlSymbols',nsym,'NREPerPRB',info.NREPerPRB,'dataRE',numel(ind), ...
  'dmrsRE',numel(di),'G',double(info.G),'TBS',double(nrTBS('16QAM',1,208,info.NREPerPRB,.658)), ...
  'dmrsSymbols',join(string(unique(dsym)-1),';'));
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
end,end,end
phyGrid=struct2table(rows);budgets=struct([]);target=253.43081411586903;
for dtype=1:2,for groups=1:(dtype+1)
 d=phyGrid(phyGrid.dmrsType==dtype & phyGrid.cdmGroups==groups & phyGrid.dlSymbols==14,:);
 for nsym=[0 4:12]
  stbs=0;if nsym>0,ss=phyGrid(phyGrid.dmrsType==dtype & phyGrid.cdmGroups==groups & phyGrid.dlSymbols==nsym,:);stbs=ss.TBS;end
  for mode={'split','on_reuse','always_active'}
   if strcmp(mode{1},'split'),nd=28;ns=4;elseif strcmp(mode{1},'on_reuse'),nd=56;ns=8;else,nd=112;ns=16;end
   for reserve=[0 1]
    capacity=((nd-reserve)*d.TBS+ns*stbs)/.020/1e6;
    row=struct('dmrsType',dtype,'cdmGroups',groups,'specialDLSymbols',nsym,'windowMode',string(mode{1}), ...
     'reservedDownlinkSlotsForSSB',reserve,'DTransportBlockBits',d.TBS,'STransportBlockBits',stbs,'downlinkSlots',nd-reserve, ...
     'specialBlocks',ns*double(nsym>0),'capacityMbps',capacity,'paperTargetMbps',target,'targetBelowCapacity',target<=capacity, ...
     'evidence','conditional capacity only; not a claim about author scheduling');
    if isempty(budgets),budgets=row;else,budgets(end+1)=row;end %#ok<SAGROW>
   end
  end
 end
end,end
out=fullfile(root,'results_throughput_alignment','capacity');if ~exist(out,'dir'),mkdir(out);end
writetable(phyGrid,fullfile(out,'phy_grid.csv'));writetable(struct2table(budgets),fullfile(out,'budget_grid.csv'));
fprintf('THROUGHPUT_CAPACITY_AUDIT_COMPLETE phyAllocations=%d conditionalBudgets=%d\n',height(phyGrid),numel(budgets));
