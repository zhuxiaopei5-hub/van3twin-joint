function metadata=reproduction_metadata(cfg)
%REPRODUCTION_METADATA Record configuration, source and reused asset hashes.
root=fileparts(fileparts(mfilename('fullpath')));
metadata.config=cfg;
metadata.matlabVersion=version;
metadata.createdUtc=char(datetime('now','TimeZone','UTC'));
metadata.revision=jsondecode(fileread(fullfile(root,'source_revision.json')));
metadata.channelTimeResolution=cfg.dT;
metadata.observationOffsets=cfg.measOffsets;
metadata.probabilityModel='Four-state coordinated-turn adaptation; literal reference is PROB_PAPER';
end
