function make_motion(ids,profiles)
% Drive the local six-component geometric model using a fixed roadside sensor.
% The original files beside this driver are byte-for-byte copies.
here=fileparts(fileparts(mfilename('fullpath')));
if nargin<1,ids=101:105;end
if nargin<2,profiles={'nominal','double','variable','slow'};end
for j=1:numel(profiles)
 name=profiles{j};outdir=fullfile(here,'motion_raw','radar',name);
 if ~isfolder(outdir),mkdir(outdir);end
 for id=ids
  make_one(outdir,name,id);
  fprintf('Radar %s %d complete\n',name,id);
 end
end
end

function make_one(outdir,name,id)
cfg=lbs_config();cfg.hUE=1.8;g=[-4,4.65,5];
mult=1+strcmp(name,'double');
cfg.meas.sigTheta=cfg.meas.sigTheta*mult;
cfg.meas.sigPhi=cfg.meas.sigPhi*mult;
cfg.meas.sigD=cfg.meas.sigD*mult;
cfg.meas.sigV=cfg.meas.sigV*mult;
rng(610000+id,'twister');
n=1124;
t=(1:n)*cfg.dT;
ts=cfg.measOffsets(:)+t;
[X,V]=trajectory([0;ts(:)],name);
Z=struct('pos',reshape(X,2,1,[]),'vel',reshape(V,2,1,[]),'measNoise',randn(4,1,numel(ts)+1));
z=zeros(4,numel(ts)+1);
for i=1:size(z,2),z(:,i)=radar_observation(Z,i,1,g,cfg);end
% Only z, fixed pose and timestamps enter the trackers below.
state=track(z,ts,cfg,g);
assert(all(isfinite(state),'all'));
assert(max(abs(sum(state(:,12:14),2)-1))<1e-9);
if id==101
 % A prefix run cannot see, or be changed by, observations beyond the prefix.
 q=track(z(:,1:1+4*240),ts(:,1:240),cfg,g);
 assert(max(abs(q-state(1:240,:)),[],'all')<1e-10);
end
writematrix(state,fullfile(outdir,sprintf('%d.csv',id)));
writematrix([[0;ts(:)],z.'],fullfile(outdir,sprintf('%d_z.csv',id)));
end

function [X,V]=trajectory(t,name)
v=5-2*strcmp(name,'slow');
x=-27.5+v*t;u=v*ones(size(t));
if strcmp(name,'variable')
 w=2*pi/7.5;x=x+(2/w)*(1-cos(w*t));u=u+2*sin(w*t);
end
X=[x';-1.75*ones(size(x'))];V=[u';zeros(size(u'))];
end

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
