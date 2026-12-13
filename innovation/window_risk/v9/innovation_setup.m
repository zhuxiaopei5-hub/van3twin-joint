function e=innovation_setup()
%INNOVATION_SETUP Independent code; frozen reference files are never edited.
root=fileparts(mfilename('fullpath'));ref=fullfile(root,'reference','lbs_handover');
addpath(ref,fullfile(ref,'common'),fullfile(ref,'L1_interruption'),fullfile(ref,'L2_tracking'),fullfile(ref,'L3_link'));
addpath(root,fullfile(root,'src'),fullfile(root,'tests'));
cfg=innovation_config();bank=load_throughput_bank(ref);p=throughput_profiles(cfg);
p=p(strcmp({p.name},cfg.innovation.profile));assert(isscalar(p));
P=load(fullfile(ref,'results','L3_phy_lut.mat'),'phy');
e=struct('root',root,'reference',ref,'cfg',cfg,'bank',bank,'profile',p,'legacyPHY',P.phy);
end
