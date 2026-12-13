function result=paper_local_track_case(data,cfg)
%PAPER_LOCAL_TRACK_CASE No truth or scenario metadata enters inference.
f=paper_route_tracker('init',cfg);nb=size(data.Z,3);
result.p=zeros(3,4,nb);result.x=zeros(6,4,nb);result.update=false(4,nb);
result.blockP=zeros(3,nb);result.position=zeros(2,4,nb);result.ready=false(4,nb);
result.heading=nan(4,nb);result.active=false(4,nb);
o=paper_route_tracker('step',f,data.initialObservation,data.R,data.g,-cfg.dT,0,1,cfg);f=o{1};
for l=1:nb
 for i=1:4
  o=paper_route_tracker('step',f,data.Z(:,i,l),data.R,data.g,data.t(i,l),l,i,cfg);f=o{1};
  result.p(:,i,l)=o{3};result.position(:,i,l)=o{2};result.update(i,l)=o{4};
  result.ready(i,l)=f.frame.ready;result.heading(i,l)=f.frame.heading;result.active(i,l)=f.originalActive;
  if f.originalActive,result.x(:,i,l)=f.x;end
 end
 result.blockP(:,l)=result.p(:,4,l);
end
f=paper_route_tracker('finish',f);result.guardCount=f.guardCount;result.frame=f.frame;
end
