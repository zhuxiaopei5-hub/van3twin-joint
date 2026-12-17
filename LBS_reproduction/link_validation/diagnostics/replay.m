function replay(w,n)
% Post-hoc diagnostics only. Preserve both observed handover sequences and all resources.
assert(system('sha256sum --quiet -c verified.lock')==0);
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
seeds=reshape(983000+(100:100:600)'+(1:20),1,[]);
for seed=seeds(w:n:end)
 timer=tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);name=sprintf('split/s%d.csv',seed);if isfile(name),continue;end
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 F=fopen([name '.part'],'w');assert(F>0);
 fprintf(F,'seed,route,K,arm,Mbps,geoMbps,crc,same,different,otherGap,diffTime,otherGapTime\n');
 pos=reshape(h.pos(:,1,:),2,[]);
 if mod(seed,100)==1
  writematrix([pos' h.cacheIndex' h.los'],sprintf('split/positions%d.csv',route));
 end
 for k=[16 32]
  r={run_prob(h,sc,c,phy,k,true),run_radio(h,sc,c,phy,'DIST',k,0,true)};
  for j=1:2
   z=beams(r{j},h,sc,c);s=z.both;ref=payload(s,c,pr,bank);T=r{j}.T;
   % Counterfactual both ends point at geometric direction, irrespective of tracker.
   a=r{j};ok=s(:,3)>0;ii=floor((s(ok,1)+1e-10)/c.dT)+1;g=s(ok,3);
   d=pos(:,ii)'-sc.gNB(g,1:2);a.rec.beams(ok,1:2)=[atan2(d(:,2),d(:,1)) atan2(c.hUE-sc.gNB(g,3),hypot(d(:,1),d(:,2)))];
   b=beams(a,h,sc,c);base=payload(b.both,c,pr,bank);
   % Split the event clock at the union of both sets of boundaries.
   u=r{3-j}.rec.segments;t=unique([s(:,1);u(:,1);T]);lo=t(1:end-1);hi=t(2:end);
   idx=discretize(lo,[s(:,1);T]);other=discretize(lo,[u(:,1);T]);
   v=s(idx,:);v(:,1:2)=[lo hi];g=v(:,3);q=u(other,3);
   mask=[g==q & g>0,g~=q & q>0 & g>0,q==0 & g>0];loss=zeros(1,3);
   for m=1:3
    x=v;x(~mask(:,m) & g>0,4)=16;p=payload(x,c,pr,bank);loss(m)=p.crcLostBits/T/1e6;
   end
   assert(abs(sum(loss)-ref.crcLostBits/T/1e6)<1e-6);
   fprintf(F,'%d,%d,%d,%d,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g\n',seed,route,k,j,ref.throughputMbps,base.throughputMbps,ref.crcLostBits/T/1e6,loss,sum((hi-lo).*mask(:,2:3),1));
  end
 end
 fclose(F);movefile([name '.part'],name);fprintf('done %d %.2fs\n',seed,toc(timer));
end
end
