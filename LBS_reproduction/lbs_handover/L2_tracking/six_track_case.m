function result=six_track_case(data,cfg)
%SIX_TRACK_CASE Inference consumes only noisy polar data, time and sensor pose.
f=six_geom_ekf('init',data.initialObservation,data.R,data.g,cfg);
intent=six_intent('init',-cfg.dT);nb=size(data.Z,3);
result.p=zeros(3,4,nb);result.pKinematic=zeros(3,4,nb);result.x=zeros(6,4,nb);
result.blockP=zeros(3,nb);result.blockX=zeros(6,nb);result.update=false(4,nb);
result.eligible=false(4,nb);result.ready=false(4,nb);
result.receding=false(4,nb);
for l=1:nb
 b=six_geom_ekf('begin',f,data.g,cfg);
 for i=1:4
  o=six_geom_ekf('observe',b,data.Z(:,i,l),data.R);b=o{1};
  io=six_intent('step',intent,o{2},o{4},data.t(i,l),cfg);intent=io{1};
  result.x(:,i,l)=o{2};result.p(:,i,l)=io{2};result.pKinematic(:,i,l)=o{3};
  result.eligible(i,l)=io{3};result.ready(i,l)=intent.ready;
  result.update(i,l)=io{3};result.receding(i,l)=data.Z(4,i,l)<0;
 end
 o=six_geom_ekf('finish',b);f=o{1};result.blockX(:,l)=o{2};result.blockP(:,l)=result.p(:,4,l);
end
end
