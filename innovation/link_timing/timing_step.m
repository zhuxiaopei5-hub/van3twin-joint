function [state,act,record]=timing_step(state,s,xy,course,proposed,dtc,ss,G,atlas,K,mode)
% A causal decision at block boundaries. No route, absolute time, future gains or realised interruption.
% atlas(:,3:end) holds historical fractional loss conditional on a spatial bin.
act=0;record=[];state.age=state.age+1;
if mode==3
 act=proposed;if act>0,record=[s act 0 act 1 0 0];end
 return
end
if proposed>0
 state.goal=proposed;state.age=0;
end
if state.age>75,state.goal=0;end
goal=state.goal;
if ~isfinite(course),return;end
u=[cos(course) sin(course)];d=G(:,1:2)-xy(:)';
range=hypot(hypot(d(:,1),d(:,2)),G(:,3)-1.5);
forward=d*u';futureDist=vecnorm(d-14*u,2,2);
[~,near]=min(futureDist);
% A transverse relay must retain its distance advantage into the next second.
other=0;
if mode==2 && near~=s && dtc(near)>=max(1,K) && forward(near)>0 && range(near)+3<range(s)
 other=near;
end
if goal==0 && other==0,return;end
if goal==s,goal=0;state.goal=0;end
if goal==0 && other==0,return;end
% Project only from observed heading. Use nearest historical spatial cells, never test-track labels.
h=(0:.1:1.5)';future=xy(:)'+14*h*u;
dist2=(atlas(:,1)-future(:,1)').^2+(atlas(:,2)-future(:,2)').^2;
[~,ix]=min(dist2,[],1);risk=atlas(ix,3:end);
% Blend short-horizon residual risk from the last completed SS sweep.
link=1./(1+exp((ss(:)'-8)/1.8));
risk=min(1,risk+0.045*exp(-h/.22)*link);
lost=100*sum(risk,1);short=100*sum(risk(1:6,:),1);
cost=16.5; % expected equivalent lost transmission time in ms at the first observation
best=0;why=0;
for a=unique([goal other])
 if a==0,continue;end
 if a==goal
  % If a switch is unavoidable within the horizon, compare now with delayed execution.
  mandatory=forward(a)>0 && futureDist(a)+3<futureDist(s);
  merit=lost(s)-lost(a)-cost*(1-mandatory);
  if mandatory && short(a)>short(s)+1,merit=-inf;end
  if mandatory && abs(short(s)-short(a))<1 && range(a)+3<range(s) && ss(a)>8
   merit=max(merit,0.1);
  end
  type=1;
 else
  % A temporary station incurs an extra handover, even if a later direct switch is inevitable.
  merit=lost(s)-lost(a)-cost;
  type=2;
  if ss(a)<7,merit=-inf;end
 end
 if merit>best,best=merit;act=a;why=type;end
end
record=[s goal other act why lost(s) best];
end
