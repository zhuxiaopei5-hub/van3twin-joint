function batch_ptc(stage,w,n)
[c,sc,rt,phy,pr,bank]=setup_lbs();
dev=strcmp(stage,'dev');assert(dev || strcmp(stage,'final'));
arms={'consecutive','algorithm2','valid_sum','A3_1dB','A3_3dB','DIST'};
modes={'consecutive_text','algorithm2','cumulative_algorithm'};
if dev
 base=961000; seeds=reshape(base+[200;500;600]+[1 2 3 9 10],1,[]);ks=[16 32]; aa=1:3;
 if w==1,tests;end
else
 assert(system('sha256sum --quiet -c verified.lock')==0);
 base=972000;seeds=reshape(base+(100:100:600)'+(1:20),1,[]);ks=[0 2 4 8 16 32];aa=1:6;
end
for seed=seeds(w:n:end)
 timer=tic;route=floor((seed-base)/100);c.sceneSeed=seed;
 name=fullfile(stage,sprintf('s%d.csv',seed));
 if isfile(name),continue;end
 g=prepare_resource_scene(precompute_route_osm(sc,rt,c,route,seed),sc);h=extra_times(g,c);
 [~,s0]=max(g.rsrp_cb(:,1));
 f=fopen([name '.part'],'w');assert(f>0);
 fprintf(f,'route,seed,method,K,seconds,nHO,rate,intPct,meanMs,pingpong,BER,Mbps,losPct,ber2Pct,ber3Pct,planned,delivered,crcLost,gapLost,path,peakGap,triggered\n');
 for k=ks
  for a=aa
   ts=h.TintIsac;
   if a<=3
    c.paper.counterConvention=modes{a};r=run_prob(h,sc,c,phy,k,true);assert(all(r.eventReasons==1));
    if dev || (seed==972601 && (k==16 || k==32))
     tag=fullfile(stage,sprintf('%d_%d_%s.csv',seed,k,arms{a}));
     writematrix([r.rec.measurementT' r.rec.p' r.rec.upd' r.rec.trace'],[stage '/p_' tag(numel(stage)+2:end)]);
     writematrix(r.events,[stage '/e_' tag(numel(stage)+2:end)]);
    end
   elseif a==6
    r=run_radio(h,sc,c,phy,'DIST',k,0,true);
   else
    c.paper.counterConvention='consecutive_text';r=run_radio(h,sc,c,phy,'A3',k,2*(a-4)+1,true);ts=h.TintComm;
   end
   assert(all(abs(r.events(:,3)-r.events(:,2)-reshape(ts(1:r.nTriggered),[],1))<1e-9));
   m=account_throughput_profile(r.rec.segments,c,pr,bank);
   assert(abs(m.capacityMbps-255.2544)<1e-6 && r.nTriggered-r.nHO<=1 && abs(r.Tint+r.connectedTime-r.T)<1e-7);
   path=sprintf('%d-', [s0;r.events(1:r.nHO,5)]);
   fprintf(f,'%d,%d,%s,%d,',route,seed,arms{a},k);
   fprintf(f,'%.14g,',[r.T,r.nHO,r.rate,r.intPct,1000*r.meanTint,r.pingpong,m.BER,m.throughputMbps,100*r.losOut,100*r.berOut2,100*r.berOut3,m.scheduledBits,m.deliveredBits,m.crcLostBits,m.interruptionLostBits]);
   fprintf(f,'%s,%.14g,%d\n',path,max([0;diff(r.interruptionIntervals,1,2)]),r.nTriggered);
  end
 end
 fclose(f);movefile([name '.part'],name);fprintf('done %s R%d seed %d %.2fs\n',stage,route,seed,toc(timer));
end
end
