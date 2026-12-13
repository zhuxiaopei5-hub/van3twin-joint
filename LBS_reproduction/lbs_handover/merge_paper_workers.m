%MERGE_PAPER_WORKERS Merge disjoint completed route shards atomically.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'));
revision=paper_revision(root);cfg=paper_repro_config();completed=false(6,20);trace=[];
for label={'12','34','56'}
 file=fullfile(root,'results_original_reference','workers',['synthetic_routes_' label{1}],'checkpoint.mat');
 C=load(file);assert(isequal(C.revision,revision) && isequal(C.c,cfg) && all(C.completed(C.routes,:),'all'));
 assert(~any(completed(C.routes,:),'all'),'Overlapping worker ownership');
 if ~exist('records','var'),records=C.records;end
 for route=C.routes,records(4,:,route,:)=C.records(4,:,route,:);end
 completed(C.routes,:)=true;if ~isempty(C.trace),trace=C.trace;end
end
assert(all(completed,'all') && ~isempty(trace));c=cfg;Ks=C.Ks;algs=C.algs;
folder=fullfile(root,'results_original_reference','routes','synthetic_nmc20');if ~exist(folder,'dir'),mkdir(folder);end
final=fullfile(folder,'checkpoint.mat');assert(~exist(final,'file'),'Main synthetic computation has already started; refuse concurrent replacement');
temp=fullfile(folder,'checkpoint.ready.mat');save(temp,'records','completed','trace','revision','c','Ks','algs');
movefile(temp,final);fprintf('ORIGINAL_SYNTHETIC_WORKERS_MERGED: 120 scenes, 720 original-equation evaluations\n');
