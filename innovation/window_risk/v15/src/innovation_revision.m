function revision=innovation_revision(root)
files=[dir(fullfile(root,'*.m'));dir(fullfile(root,'src','*.m'));dir(fullfile(root,'tests','*.m'))];rows=struct([]);
for j=1:numel(files)
 f=fullfile(files(j).folder,files(j).name);hash=innovation_file_sha256(f);
 row=struct('path',strrep(f(numel(root)+2:end),filesep,'/'),'sha256',hash);
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
end
f=fullfile(root,'experiments','calibration','runtime_budget.json');
if exist(f,'file'),rows(end+1)=struct('path','experiments/calibration/runtime_budget.json','sha256',innovation_file_sha256(f));end
f=fullfile(root,'experiments','calibration','link_model.json');
if exist(f,'file'),rows(end+1)=struct('path','experiments/calibration/link_model.json','sha256',innovation_file_sha256(f));end
for name={'public_map_synthetic.mat','public_map_osm.mat','public_maps.json'}
 f=fullfile(root,'experiments','calibration',name{1});if exist(f,'file'),rows(end+1)=struct('path',['experiments/calibration/' name{1}],'sha256',innovation_file_sha256(f));end
end
[~,order]=sort({rows.path});revision=struct('files',rows(order),'baselineRelease','LBS-REPRO-20261206-v1');
end
