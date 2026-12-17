function tests_local()
[c,sc,rt,phy]=setup_lbs(); c.sceneSeed=40101;
g=prepare_resource_scene(precompute_route_osm(sc,rt,c,1,c.sceneSeed),sc);
t=rng;h=extra_times(g,c);assert(isequal(t,rng));h2=extra_times(g,c);
assert(isequal(h.TintComm,h2.TintComm) && isequal(h.TintIsac,h2.TintIsac));
for s={h.TintComm,h.TintIsac}
 x=s{1};assert(all(x>0) && numel(x)>128 && ~isequal(x(1:64),x(65:128)));
end
assert(isequal(filter_ss([],[-60;-70],1/8),[-60;-70]));
assert(isequal(filter_ss([-60;-70],[-68;-62],1/8),[-61;-69]));
for u=[0,pi/2,pi,-pi/2]
 G=[-70 0 10; 60 1 10; 0 80 10; 0 -80 10; 110 1 10];
 G(:,1:2)=G(:,1:2)*[cos(u) sin(u);-sin(u) cos(u)];
 for j=1:3
  phi=[0 pi/2 -pi/2];
  assert(select_station(G,1,[0;0],u,j,c,true,u+phi(j))==j+1);
 end
end
c.alpha=1; r=run_radio(h,sc,c,phy,'A3',0,1,true);
q=simulate_resource_baseline(g,sc,c,phy,'A3',0,1,true);
assert(r.nHO>64 && isequal(r.events(1:64,:),q.events(1:64,:)));
assert(abs(diff(r.events(65,2:3))-h.TintComm(65))<1e-10);
c.alpha=1/8; r=run_radio(h,sc,c,phy,'A3',0,1,true);
past=h;past.rsrpNoise(:,501:end)=randn(size(past.rsrpNoise(:,501:end)))*20;
q=run_radio(past,sc,c,phy,'A3',0,1,true);
assert(isequal(r.events(r.events(:,1)<10,:),q.events(q.events(:,1)<10,:)));
disp('SAMPLING_FILTER_ROTATION_CAUSALITY_OK');
end
