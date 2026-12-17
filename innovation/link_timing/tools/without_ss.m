function without_ss(w,n)
% Secondary diagnostic. Keep acquisition and PHY unchanged. The +Inf sentinel
% makes the SS risk term zero, bypasses the minimum SS check and permits ties.
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
atlas=readmatrix('atlas.csv');
seeds=reshape(991000+(100:100:600)'+(1:20),1,[]);
for seed=seeds(w:n:end)
 timer=tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);name=sprintf('ablation/s%d.csv',seed);
 if isfile(name),continue;end
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 h.rsrpNoise(:)=Inf;
 f=fopen([name '.part'],'w');
 fprintf(f,'seed,route,K,arm,Mbps,gap,crc,BER,out2,out3,count,pp,extra,path,triggers\n');
 for k=[16 32]
  r=run_online(h,sc,c,phy,k,true,atlas,2);
  z=beams(r,h,sc,c);m=payload(z.both,c,pr,bank);
  assert(r.nHO==r.nTriggered && abs(m.capacityMbps-255.2544)<1e-6);
  fprintf(f,'%d,%d,%d,noSS,%.13g,%.13g,%.13g,%.13g,%.13g,%.13g,%d,%d,%d,',seed,route,k,m.throughputMbps,m.interruptionLostBits/h.T/1e6,m.crcLostBits/h.T/1e6,m.BER,m.b2,m.b3,r.nHO,r.pingpong,nnz(r.eventReasons==2));
  fprintf(f,'%d-',[r.rec.segments(1,3);r.events(:,5)]);fprintf(f,',');fprintf(f,'%.7g|',r.events(:,1));fprintf(f,'\n');
 end
 fclose(f);movefile([name '.part'],name);fprintf('done %d %.2fs\n',seed,toc(timer));
end
end
