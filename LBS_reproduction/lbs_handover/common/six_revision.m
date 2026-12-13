function revision=six_revision(root)
%SIX_REVISION Hash actual implementation files used by the validation gate.
paths={'lbs_config.m','L2_tracking/six_geom_ekf.m','L2_tracking/six_intent.m', ...
 'L2_tracking/six_track_case.m','L2_tracking/imm_ekf.m','L2_tracking/imm_transition.m', ...
 'L2_tracking/simulate_handover.m','common/six_revision.m'};
revision=struct('path',paths,'sha256',repmat({''},size(paths)));
for k=1:numel(paths)
 path=fullfile(root,paths{k});quote=char(39);
 escaped=strrep(path,quote,[quote char(34) quote char(34) quote]);
 [status,value]=system(['sha256sum -- ' quote escaped quote]);
 assert(status==0 && numel(value)>=64,'Could not hash implementation file');
 revision(k).sha256=value(1:64);
end
end
