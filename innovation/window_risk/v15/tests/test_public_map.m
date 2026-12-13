function groups=test_public_map(e)
G=[-10 0 8];poly={struct('vertices',[0 -10;5 -10;5 10;0 10],'height',30)};
map=innovation_make_public_map(G,poly,1,[-20 20 -20 20]);c=e.cfg;c.innovation.mapPrior=true;c.innovation.publicMaps={map};
[a,v]=innovation_map_loss([-5 10;0 0],0,G,c);assert(a(1)<1e-8 && a(2)>5 && all(v>=0));groups=1;
b=predict_link_belief('init',1,c);b.time(1)=1;b.delivery(1)=1.005;b.position(:,1)=[-5;0];b.variance(1)=1;
b.mean(1)=20-innovation_nominal_snr([-5;0],G,0,c);
base=predict_link_belief('predict',b,[-5 10;0 0],[1.01 2],G,0,c);q=innovation_public_predict(b,[-5 10;0 0],[1.01 2],G,0,c,[0 0]);
assert(abs(q.mean(1)-base.mean(1))<1e-8 && q.mean(2)<base.mean(2)-5);groups=groups+1;
c.innovation.mapPrior=false;q=innovation_public_predict(b,[-5 10;0 0],[1.01 2],G,0,c,[0 0]);assert(isequaln(q,base));groups=groups+1;
c.innovation.mapPrior=true;bad=map;bad.geo=struct();c.innovation.publicMaps={bad};failed=false;
try,innovation_map_loss([-5;0],0,G,c);catch ex,failed=strcmp(ex.identifier,'lbs:PrivateMap');end;assert(failed);groups=groups+1;
end
