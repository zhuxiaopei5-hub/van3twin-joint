function export_lbs()
% Coordinates are metres in the unmodified local LBS map projection.
base=fileparts(fileparts(mfilename('fullpath')));
ref=fullfile(base,'..','..','LBS_reproduction','lbs_handover');
addpath(ref,fullfile(ref,'common'));
cfg=throughput_audit_config(); cfg.speed=14; cfg.blockLen=165;
sc=build_osm_scenario(cfg);
a=struct('lat0',sc.lat0,'lon0',sc.lon0,'speed',cfg.speed,'turnRadius',cfg.imm.turnRadius, ...
    'maxTime',cfg.Tsim,'ueHeight',cfg.hUE,'sites',sc.gNB,'waypoints',{sc.routes});
a.routes=cell(1,sc.nR);
for i=1:sc.nR
    tr=route_trajectory(sc.routes{i},cfg,cfg.imm.turnRadius);
    dt=0.1; ts=unique([0:dt:tr.T, tr.T]);
    xy=zeros(numel(ts),2);
    for j=1:numel(ts)
        xy(j,:)=tr.eval(ts(j)).';
    end
    a.routes{i}=round([ts(:),xy],7);
end
out=fullfile(base,'inputs'); if ~isfolder(out),mkdir(out);end
f=fopen(fullfile(out,'lbs.json'),'w'); assert(f~=-1);
fprintf(f,'%s\n',jsonencode(a)); fclose(f);
disp(a.sites)
end
