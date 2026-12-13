function revision=throughput_revision(root,includePHY)
if nargin<2,includePHY=true;end
revision=resource_revision(root);
paths={'throughput_audit_config.m','common/throughput_profiles.m','common/account_throughput_profile.m', ...
 'common/load_throughput_bank.m','common/assert_throughput_phy_config.m','common/throughput_revision.m','L3_link/throughput_pdsch.m', ...
 'L3_link/calibrate_throughput_phy.m','tests/test_throughput_profiles.m', ...
 'run_throughput_phy.m','run_throughput_ssb_phy.m','run_throughput_validation.m','run_throughput_routes.m', ...
 'merge_throughput_routes.m','run_throughput_experiment.m','audit_throughput_capacity.m', ...
 'assets/paper_reference/throughput_protocol.json'};
if includePHY
 for g=[1 2],for ns=[6 10 14]
  paths{end+1}=sprintf('results_throughput_alignment/phy/calibration/cdm%d_symbols%d.mat',g,ns); %#ok<AGROW>
 end,end
 for g=[1 2],paths{end+1}=sprintf('results_throughput_alignment/phy/calibration/cdm%d_symbols14_ssb.mat',g);end %#ok<AGROW>
end
for k=1:numel(paths)
 path=fullfile(root,paths{k});q=char(39);path=strrep(path,q,[q char(34) q char(34) q]);
 [status,value]=system(['sha256sum -- ' q path q]);assert(status==0 && numel(value)>=64);
 revision(end+1)=struct('path',paths{k},'sha256',value(1:64)); %#ok<AGROW>
end
end
