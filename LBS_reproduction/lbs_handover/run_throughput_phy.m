%RUN_THROUGHPUT_PHY Six independent TBS/DMRS allocations, frozen before routes.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L3_link'));
cfg=throughput_audit_config();groups=str2double(getenv('LBS_TP_CDM'));assert(ismember(groups,[1 2]));
phase=getenv('LBS_TP_PHASE');assert(ismember(phase,{'calibration','validation'}));
out=fullfile(root,'results_throughput_alignment','phy',phase);if ~exist(out,'dir'),mkdir(out);end
for nSymbols=[14 6 10]
 file=fullfile(out,sprintf('cdm%d_symbols%d.mat',groups,nSymbols));
 if exist(file,'file'),C=load(file);assert_throughput_phy_config(C.cfg,cfg);assert(C.result.phy.cdmGroups==groups && C.result.phy.dlSymbols==nSymbols);continue;end
 if strcmp(phase,'calibration') && groups==2 && nSymbols==14
  C=load(fullfile(root,'results','L3_phy_lut.mat'));[~,~,meta]=throughput_pdsch(cfg,groups,nSymbols);
  assert(C.phy.tbs==meta.tbs && C.phy.G==meta.G);
  names=fieldnames(C.phy);for j=1:numel(names),meta.(names{j})=C.phy.(names{j});end
  result=struct('phy',meta,'nTrials',40,'seedBase',1000,'origin','unchanged previously validated reference LUT');
 else
  if strcmp(phase,'calibration'),snrs=cfg.throughputAudit.snrGrid;n=cfg.throughputAudit.calibrationTrials;seed=110000;
  else,snrs=cfg.throughputAudit.validationSNR;n=cfg.throughputAudit.validationTrials;seed=220000;end
  result=calibrate_throughput_phy(cfg,groups,nSymbols,snrs,n,seed);
 end
 save(file,'result','cfg');fprintf('THROUGHPUT_PHY_SAVED %s\n',file);
end
fprintf('THROUGHPUT_PHY_WORKER_COMPLETE groups=%d phase=%s\n',groups,phase);
