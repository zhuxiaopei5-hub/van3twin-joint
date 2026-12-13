function revision=target_revision(root)
%TARGET_REVISION Fingerprint original core, target policy, validation and assets.
revision=paper_revision(root);
paths={'paper_target_config.m','L2_tracking/paper_target_policy.m','L2_tracking/simulate_paper_handover_target.m', ...
 'common/poor_link_metrics.m','common/target_revision.m','tests/test_target_policy.m', ...
 'run_target_validation.m','run_target_routes.m','merge_target_routes.m', ...
 'results/L3_phy_lut.mat','results_osm/osm_raytrace_cache.mat','data/baoan.osm','data/baoan_map2d.json'};
for k=1:numel(paths)
 p=fullfile(root,paths{k});q=char(39);p=strrep(p,q,[q char(34) q char(34) q]);
 [status,value]=system(['sha256sum -- ' q p q]);assert(status==0 && numel(value)>=64);
 revision(end+1)=struct('path',paths{k},'sha256',value(1:64)); %#ok<AGROW>
end
end
