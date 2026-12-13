%RUN_THROUGHPUT_SSB_PHY Rate matching around an actual 20PRB x4-symbol SSB.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L3_link'));
cfg=throughput_audit_config();groups=str2double(getenv('LBS_TP_CDM'));phase=getenv('LBS_TP_PHASE');
assert(ismember(groups,[1 2]) && ismember(phase,{'calibration','validation'}));
out=fullfile(root,'results_throughput_alignment','phy',phase);if ~exist(out,'dir'),mkdir(out);end
file=fullfile(out,sprintf('cdm%d_symbols14_ssb.mat',groups));
if exist(file,'file'),C=load(file);assert_throughput_phy_config(C.cfg,cfg);return;end
if strcmp(phase,'calibration'),snrs=cfg.throughputAudit.snrGrid;n=cfg.throughputAudit.calibrationTrials;seed=610000;
else,snrs=cfg.throughputAudit.validationSNR;n=cfg.throughputAudit.validationTrials;seed=720000;end
result=calibrate_throughput_phy(cfg,groups,14,snrs,n,seed,true);save(file,'result','cfg');
fprintf('THROUGHPUT_SSB_PHY_COMPLETE cdm=%d phase=%s TBS=%d G=%d reservedRE=%d\n', ...
 groups,phase,result.phy.tbs,result.phy.G,result.phy.reservedRE);
