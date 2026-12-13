function audit_previous_worlds(runId)
root=fileparts(fileparts(mfilename('fullpath')));ref=jsondecode(fileread(fullfile(root,'reference_previous.json')));ref.project=fullfile(root,ref.project);
out=fullfile(root,'experiments','pilot',runId);folders=dir(fullfile(out,'*_r*'));rows=struct([]);
for k=1:numel(folders)
 d=fullfile(folders(k).folder,folders(k).name);files=dir(fullfile(d,'world_*.mat'));
 for j=1:numel(files)
  before=load(fullfile(ref.project,'experiments','pilot',ref.previousRun,folders(k).name,files(j).name),'geo');
  after=load(fullfile(d,files(j).name),'geo');assert(isequaln(before.geo,after.geo));
  row=struct('dataset',string(folders(k).name),'world',string(files(j).name),'exactlyEqual',true);
  if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
 end
end
writetable(struct2table(rows),fullfile(out,'previous_worlds_audit.csv'));
fprintf('PREVIOUS_PHYSICAL_WORLDS_IDENTICAL %d\n',numel(rows));
end
