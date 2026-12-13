%AUDIT_PHY_RESOURCE_BUDGETS Capacity-only sensitivity to an unlisted DMRS setting.
root=fileparts(mfilename('fullpath'));cfg=paper_resource_config();P=load(fullfile(root,'results','L3_phy_lut.mat'));
carrier=nrCarrierConfig('SubcarrierSpacing',cfg.scs/1e3,'NSizeGrid',cfg.NRB);rows=struct([]);
for groups=[2 1]
 pdsch=nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:cfg.NRB-1);
 pdsch.DMRS.DMRSTypeAPosition=2;pdsch.DMRS.DMRSAdditionalPosition=1;pdsch.DMRS.NumCDMGroupsWithoutData=groups;
 [~,info]=nrPDSCHIndices(carrier,pdsch);
 tbs=nrTBS(pdsch.Modulation,pdsch.NumLayers,numel(pdsch.PRBSet),info.NREPerPRB,cfg.codeRate);
 if groups==2,assert(tbs==P.phy.tbs);end
 row=struct('dmrsCDMGroupsWithoutData',groups,'NREPerPRB',info.NREPerPRB,'TBS',tbs,'isSimulationConfiguration',groups==2, ...
  'figurePDSCHCapacityMbps',28*tbs/.020/1e6,'onDurationDownlinkUpperMbps',56*tbs/.020/1e6, ...
  'onDurationAllSpecialUpperMbps',64*tbs/.020/1e6,'alwaysActiveDownlinkUpperMbps',112*tbs/.020/1e6, ...
  'scope',"capacity_only_no_alternative_BLER_or_route_simulation");
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
end
out=fullfile(root,'results_resource_ablation','full_routes');if ~exist(out,'dir'),mkdir(out);end
T=struct2table(rows);writetable(T,fullfile(out,'phy_budget_sensitivity.csv'));disp(T);
fprintf('PHY_RESOURCE_BUDGET_AUDIT_COMPLETE\n');
