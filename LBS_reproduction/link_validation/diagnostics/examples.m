function examples
assert(system('sha256sum --quiet -c verified.lock')==0);
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
F=fopen('audit/examples.csv','w');assert(F>0);
fprintf(F,'route,seed,K,start,end,probCell,distCell,probCRC,distCRC,crcSaving\n');
for route=1:6
 seed=983001+100*route;c.sceneSeed=seed;
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 for k=[16 32]
  a=run_prob(h,sc,c,phy,k,true);b=run_radio(h,sc,c,phy,'DIST',k,0,true);
  p=beams(a,h,sc,c);d=beams(b,h,sc,c);t=unique([p.both(:,1);d.both(:,1);a.T]);
  x=t(1:end-1);y=t(2:end);
  q={p.both,d.both};v=cell(1,2);
  for j=1:2
   u=q{j};v{j}=u(discretize(x,[u(:,1);a.T]),:);v{j}(:,1:2)=[x y];
  end
  pair=[v{1}(:,3) v{2}(:,3)];first=find([true;any(diff(pair)~=0,2)]);last=[first(2:end)-1;numel(x)];
  loss=zeros(length(first),2);
  for j=1:2
   total=payload(q{j},c,pr,bank);
   for m=1:numel(first)
    u=v{j};off=true(size(x));off(first(m):last(m))=false;u(off & u(:,3)>0,4)=16;
    z=payload(u,c,pr,bank);loss(m,j)=z.crcLostBits/a.T/1e6;
   end
   assert(abs(sum(loss(:,j))-total.crcLostBits/a.T/1e6)<1e-6);
  end
  for m=1:numel(first)
   fprintf(F,'%d,%d,%d,%.10g,%.10g,%d,%d,%.12g,%.12g,%.12g\n',route,seed,k,x(first(m)),y(last(m)),pair(first(m),:),loss(m,:),loss(m,2)-loss(m,1));
  end
 end
 fprintf('examples R%d done\n',route);
end
fclose(F);
end
