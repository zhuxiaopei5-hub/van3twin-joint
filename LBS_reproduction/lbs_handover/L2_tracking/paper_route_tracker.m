function out=paper_route_tracker(cmd,varargin)
%PAPER_ROUTE_TRACKER Printed six-state recursion in an explicitly local frame.
% Input: observed polar data, sensor pose and timestamps only. Approach and
% acquisition use Eq.(5)'s polar KF; probability remains frozen. No Cartesian
% velocity state or geometric intent classifier is substituted for Eq.(9).
switch cmd
 case 'init'
  cfg=varargin{1};out=struct('frame',paper_frame('init'),'filter',[],'block',[], ...
   'blockIndex',0,'kf',[],'time',NaN,'x',[],'p',cfg.imm.p0(:),'position',[], ...
   'originalActive',false,'eligible',false,'guardCount',0,'blockLog',zeros(0,3));
 case 'step'
  [f,z,R,g,t,l,i,cfg]=varargin{:};dt=0;if isfinite(f.time),dt=t-f.time;end
  c=cfg;c.dT=dt;
  if isempty(f.kf),f.kf=kf_polar('init',z,cfg);f.kf.P=R;polar=z;
  else,o=kf_polar('step',f.kf,z,R,c);f.kf=o{1};polar=o{2};end
  f.frame=paper_frame('step',f.frame,z,R,g,t,cfg,z(4)<0);
  f.originalActive=false;f.eligible=false;
  xyz=g'+polar(3)*[cos(polar(2))*cos(polar(1));cos(polar(2))*sin(polar(1));sin(polar(2))];
  f.position=xyz(1:2);
  if f.frame.ready
   transformed=paper_frame('transform',f.frame,z,R);localZ=transformed{1};localR=transformed{2};
   valid=cos(localZ(1))<-cfg.paper.frameMinCos;
   if valid
    try
     seed=false;
     if isempty(f.filter)
      f.filter=paper_imm_ekf('init',localZ,localR,cfg);
      c=cfg;c.dT=0;f.block=paper_imm_ekf('begin',f.filter,c);f.blockIndex=l;
      f.x=f.filter.combined;f.p=f.filter.p;seed=true;
     elseif isempty(f.block) || f.blockIndex~=l
      f=commit(f);c=cfg;c.dT=(l-f.blockIndex)*cfg.dT;
      f.block=paper_imm_ekf('begin',f.filter,c);f.blockIndex=l;
     end
     if ~seed
      o=paper_imm_ekf('observe',f.block,localZ,localR,z(4)<-cfg.tracking.recedingThreshold);
      f.block=o{1};f.x=o{2};f.p=o{3};
     end
     if i==cfg.nMeasPerBlock,f=commit(f);end
     f.position=g(1:2)'+f.frame.Q.'*f.x(3:4);
     f.originalActive=true;f.eligible=z(4)<-cfg.tracking.recedingThreshold;
    catch e
     if ~ismember(e.identifier,{'lbs:PaperModelDomain','lbs:PaperModelSingularity'}),rethrow(e);end
     f=commit(f);f.filter=[];f.block=[];f.guardCount=f.guardCount+1;
    end
   else
    f=commit(f);f.filter=[];f.block=[];f.guardCount=f.guardCount+1;
   end
  end
  f.time=t;physicalP=f.p(f.frame.permutation);
  out={f,f.position,physicalP,f.eligible};
 case 'finish'
  out=commit(varargin{1});
 case 'beam'
  [f,g,t,cfg]=varargin{:};elapsed=max(0,t-f.time);guard=false; %#ok<ASGLU>
  if f.originalActive
   theta=f.x(1);phi=f.x(2);
   if elapsed>0
    c=cfg;c.dT=elapsed;angles=zeros(3,1);
    try
     for m=1:3,o=paper_imm_ekf('model',f.x,m,c);angles(m)=o{1}(1);end
     theta=theta+atan2(sin(angles-theta),cos(angles-theta)).'*f.p;
    catch e
     if ~ismember(e.identifier,{'lbs:PaperModelDomain','lbs:PaperModelSingularity'}),rethrow(e);end
     guard=true; % explicitly reported; hold the latest observed angle
    end
   end
   direction=f.frame.Q.'*[cos(theta);sin(theta)];az=atan2(direction(2),direction(1));
  else
   c=cfg;c.dT=elapsed;z=kf_polar('predict',f.kf,c);az=z(1);phi=z(2);
  end
  out=[az;phi;double(guard)];
 otherwise,error('lbs:PaperTrackerCommand','Unknown paper tracker command');
end
end

function f=commit(f)
if isempty(f.block) || f.block.count==0,return;end
o=paper_imm_ekf('finish',f.block);f.filter=o{1};
f.blockLog(end+1,:)=[f.blockIndex f.block.count sum(f.block.updates)];
f.block=[];
end
