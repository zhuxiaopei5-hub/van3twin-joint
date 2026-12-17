function batch_timing(stage,w,n)
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
atlas=readmatrix('atlas.csv');assert(size(atlas,2)==11 && all(isfinite(atlas),'all'));
switch stage
 case 'pilot', prefix=983;reps=[1 4];cases=1:4;
 case 'dev',prefix=984;reps=1:3;cases=1:5;
 case 'test',prefix=991;reps=1:20;cases=1:5;
 otherwise,error('stage');
end
seeds=reshape(prefix*1000+(100:100:600)'+reps,1,[]);
for seed=seeds(w:n:end)
 timer=tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);name=sprintf('%s/s%d.csv',stage,seed);
 if isfile(name),continue;end
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 f=fopen([name '.part'],'w');
 fprintf(f,'seed,route,K,arm,Mbps,gap,crc,BER,out2,out3,count,pp,extra,path,triggers\n');
 for k=[16 32]
  for j=cases
   if j==1,r=run_prob(h,sc,c,phy,k,true);label='PROB';
   elseif j==2,r=run_radio(h,sc,c,phy,'DIST',k,0,true);label='DIST';
   else
    r=run_online(h,sc,c,phy,k,true,atlas,j-2);
    if j==3,label='direct';elseif j==4,label='online';else,label='phase';end
    assert(all(abs(r.events(:,1)/.02-round(r.events(:,1)/.02))<1e-8));
    if ~strcmp(stage,'test'),writematrix(r.decisions,sprintf('%s/d%d_%d_%d.csv',stage,seed,k,j));end
   end
   assert(r.nHO==r.nTriggered && all(abs(r.events(:,3)-r.events(:,2)-reshape(h.TintIsac(1:r.nHO),[],1))<1e-8));
   z=beams(r,h,sc,c);m=payload(z.both,c,pr,bank);
   assert(abs(m.capacityMbps-255.2544)<1e-6);
   bridge=0;if j>=3,bridge=nnz(r.eventReasons==2);end
   fprintf(f,'%d,%d,%d,%s,%.13g,%.13g,%.13g,%.13g,%.13g,%.13g,%d,%d,%d,',seed,route,k,label,m.throughputMbps,m.interruptionLostBits/h.T/1e6,m.crcLostBits/h.T/1e6,m.BER,m.b2,m.b3,r.nHO,r.pingpong,bridge);
   fprintf(f,'%d-',[r.rec.segments(1,3);r.events(:,5)]);fprintf(f,',');fprintf(f,'%.7g|',r.events(:,1));fprintf(f,'\n');
  end
 end
 fclose(f);movefile([name '.part'],name);fprintf('done %d %.2fs\n',seed,toc(timer));
end
end
