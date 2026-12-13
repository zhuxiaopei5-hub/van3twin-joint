function data=paper_maneuver_case(cfg,scenario,seed)
%PAPER_MANEUVER_CASE Physical trajectories and noisy polar measurements.
% Hidden position/velocity are used only by the measurement generator and
% scoring. All three labels share an identical pre-turn history distribution.
stream=RandStream('mt19937ar','Seed',seed);
T=cfg.dT;offsets=cfg.measOffsets;
turnDuration=pi*scenario.radius/(2*scenario.speed);
horizon=scenario.preTime+turnDuration+scenario.postTime;
nb=ceil(horizon/T);data.t=(0:nb-1)*T+offsets(:);
data.position=zeros(2,4,nb);data.velocity=zeros(2,4,nb);
data.Z=zeros(4,4,nb);data.R=diag([cfg.meas.sigTheta^2,cfg.meas.sigPhi^2,cfg.meas.sigD^2,cfg.meas.sigV^2]);
for l=1:nb
    for i=1:4
        t=data.t(i,l);[p,v]=trajectory(t,scenario);
        data.position(:,i,l)=p;data.velocity(:,i,l)=v;
        data.Z(:,i,l)=measurement(p,v,scenario.height)+chol(data.R,'lower')*randn(stream,4,1);
    end
end
[p,v]=trajectory(-T,scenario);
data.initialObservation=measurement(p,v,scenario.height)+chol(data.R,'lower')*randn(stream,4,1);
data.scenario=scenario;data.seed=seed;
data.evaluationMask=data.t>=scenario.preTime+0.2;
end

function [p,v]=trajectory(t,s)
p=[-s.distance-s.speed*t;s.lateral];v=[-s.speed;0];
if s.label==1 || t<=s.preTime,return;end
signTurn=1;if s.label==3,signTurn=-1;end
turnDuration=pi*s.radius/(2*s.speed);
elapsed=min(t-s.preTime,turnDuration);
heading=pi+signTurn*s.speed*elapsed/s.radius;
p=[-s.distance-s.speed*s.preTime;s.lateral]+ ...
    s.radius/signTurn*[sin(heading);-cos(heading)-1];
v=s.speed*[cos(heading);sin(heading)];
p=p+v*max(0,t-s.preTime-turnDuration);
end

function z=measurement(p,v,height)
d=norm([p;height]);
z=[atan2(p(2),p(1));atan2(height,norm(p));d;-v.'*p/d];
end
