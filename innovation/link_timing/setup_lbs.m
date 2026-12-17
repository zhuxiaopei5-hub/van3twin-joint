function [c,sc,rt,phy,pr,bank,root]=setup_lbs()
d=fileparts(mfilename('fullpath'));
root=fullfile(d,'..','..','LBS_reproduction','lbs_handover');
addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
c=throughput_audit_config(); c.speed=14;c.blockLen=165;c.alpha=1/8;
a=paper_resource_config('aligned');c.target=a.target;c.ablation=a.ablation;
assert(~c.ablation.distanceRecovery && ~c.ablation.motionGuard && ~c.ablation.turnCommit);
sc=build_osm_scenario(c); a=load(fullfile(root,'results_osm','osm_raytrace_cache.mat'));rt=a.rt;
P=load(fullfile(root,'results','L3_phy_lut.mat'));phy=P.phy;
bank=load_throughput_bank(root);pr=throughput_profiles(c);pr=pr(strcmp({pr.name},'on_ssb_prb_cdm1_s6'));
end
