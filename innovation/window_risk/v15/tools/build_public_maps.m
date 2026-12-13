function build_public_maps()
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup;c=e.cfg;out=fullfile(root,'experiments/calibration');timer=tic;meta=struct([]);
for d=1:2
 dataset='synthetic';if d==1,sc=build_scenario(c);else,dataset='osm';c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);end
 poly={};
 if d==1
  for k=1:size(sc.buildings,1)
   b=sc.buildings(k,:);poly{end+1}=struct('vertices',[b(1) b(3);b(2) b(3);b(2) b(4);b(1) b(4)],'height',inf);
  end
 else
  for k=1:numel(sc.map2d.buildings)
   b=sc.map2d.buildings(k);poly{end+1}=struct('vertices',[b.x(:) b.y(:)],'height',b.h);
  end
 end
 % Fixed 5m public grid, declared before policy outcomes; interpolation
 % uncertainty is included later. The grid contains no radio predictions.
 map=innovation_make_public_map(sc.gNB,poly,5,[sc.xLim+[-80 80] sc.yLim+[-80 80]]);
 filename=['public_map_' dataset '.mat'];save(fullfile(out,filename),'map','-v7');
 row=struct('dataset',string(dataset),'file',string(filename),'spacingMeters',5,'polygons',numel(poly),'publicGeometryOnly',true, ...
  'source','Existing public building footprints/heights and known gNB poses; no ray-tracing cache, routes, channels or truth labels', ...
  'sha256',string(innovation_file_sha256(fullfile(out,filename))));
 if isempty(meta),meta=row;else,meta(end+1)=row;end
 fprintf('PUBLIC_MAP_BUILT %s points%d polygons%d seconds%.2f\n',dataset,numel(map.blocked),numel(poly),toc(timer));
end
fid=fopen(fullfile(out,'public_maps.json'),'w');fprintf(fid,'%s\n',jsonencode(struct('maps',meta,'purpose','Model prior; not measured neighbour CSI','outcomeIndependentGeometry',true),PrettyPrint=true));fclose(fid);
end
