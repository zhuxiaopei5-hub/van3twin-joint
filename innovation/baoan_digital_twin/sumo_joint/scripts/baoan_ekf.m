function baoan_ekf(follow)
if nargin==0,follow=false;end
% Reuse the v1.3 estimator. Only propagation and motion truth use SUMO directly.
root=fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'..','..','van3twin','motion_lbs'));
meta=jsondecode(fileread(fullfile(root,'results','validation.json')));
lbs=jsondecode(fileread(fullfile(root,'..','inputs','lbs.json')));
cfg=lbs_config();cfg.hUE=1.8;g=lbs.sites(3,:);
dest=fullfile(root,'local','radar');
routes=1:6;
if follow
    dest=fullfile(root,'local','service','radar');
    routes=2;
end
if ~isfolder(dest),mkdir(dest);end
for i=routes
    if follow
        tr=readtable(fullfile(root,'turn_control','continuous','blockage','traffic.csv'));
        q=table(tr.t,tr.ego_x,tr.ego_y,'VariableNames',{'t','x','y'});
        assert(height(q)==506 && all(abs(diff(q.t)-0.1)<1e-8))
    else
        q=readtable(fullfile(root,'trajectories',sprintf('R%d.csv',i)));
        assert(abs(q.t(end)-meta.routes(i).seconds)<1e-6)
    end
    t=(1:floor((q.t(end)-max(cfg.measOffsets))/cfg.dT))*cfg.dT;
    ts=cfg.measOffsets(:)+t;
    t0=[0;ts(:)];
    % Interpolate SUMO centres. Use each interval's centre displacement for velocity.
    xy=interp1(q.t,[q.x,q.y],t0,'linear');
    v=diff([q.x,q.y])./diff(q.t);
    vel=interp1(q.t,[v;0 0],t0,'previous');vel(1,:)=0;
    rng(610141,'twister');
    Z=struct('pos',reshape(xy',2,1,[]),'vel',reshape(vel',2,1,[]),'measNoise',randn(4,1,length(t0)));
    z=zeros(4,numel(t0));
    for j=1:size(z,2),z(:,j)=radar_observation(Z,j,1,g,cfg);end
    state=track(z,ts,cfg,g);
    assert(all(isfinite(state),'all') && max(abs(sum(state(:,12:14),2)-1))<1e-9)
    prefix=track(z(:,1:961),ts(:,1:240),cfg,g);
    assert(max(abs(prefix-state(1:240,:)),[],'all')<1e-10)
    writematrix(state,fullfile(dest,sprintf('R%d.csv',i)));
    writematrix([t0,z'],fullfile(dest,sprintf('R%d_z.csv',i)));
    fprintf('R%d %d blocks validated\n',i,numel(t))
end
end
% Fourth observation closes a block. Same tracker as motion_lbs/make_motion.m.
function R=noiseCov(z,c)
% Do not read the true sensor range from the simulator's noise generator.
q=min(c.maxScale,max(1,(z(3)/c.dRef)^4));
R=q*diag([c.sigTheta,c.sigPhi,c.sigD,c.sigV].^2);
end

function rows=track(z,ts,cfg,g)
f=six_geom_ekf('init',z(:,1),noiseCov(z(:,1),cfg.meas),g,cfg);
ctx=six_intent('init',0);rows=zeros(size(ts,2),18);
for j=1:size(ts,2)
 b=six_geom_ekf('begin',f,g,cfg);
 xy=zeros(2,4);
 for i=1:4
  v=z(:,1+(j-1)*4+i);
  o=six_geom_ekf('observe',b,v,noiseCov(v,cfg.meas));b=o{1};
  a=six_intent('step',ctx,o{2},o{4},ts(i,j),cfg);ctx=a{1};
  xy(:,i)=g(1:2)'+v(3)*cos(v(2))*[cos(v(1));sin(v(1))];
 end
 assert(b.count==4);
 r=six_geom_ekf('finish',b);f=r{1};
 % available, centre, xy_raw, est xyvxvy, kinematic p, intent p, ready,
 % first sample time, block number, number of samples
 rows(j,:)=[ts(end,j),mean(ts(:,j)),mean(xy,2)',f.combined(3:6)',f.p',a{2}',ctx.ready,ts(1,j),j,b.count];
end
end
