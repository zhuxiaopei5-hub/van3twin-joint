function evaluate(stage,w,n)
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=false;
names={'PROB','DIST','A3_1dB','A3_3dB','DIST3D'};audit=strcmp(stage,'pilot');
if audit
 seeds=972000+[100 200 300 400 500 600]+1;ks=16;
elseif strcmp(stage,'dev')
 seeds=reshape(972000+(100:100:600)'+[3 8 14],1,[]);ks=[16 32];
else
 assert(strcmp(stage,'final') && system('sha256sum --quiet -c verified.lock')==0);
 seeds=reshape(983000+(100:100:600)'+(1:20),1,[]);ks=c.TTTlist;
end
for seed=seeds(w:n:end)
 timer=tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);name=fullfile(stage,sprintf('s%d.csv',seed));if isfile(name),continue;end
 h=extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c);
 h0=h;hc=coherent(h,sc,c);
 f=fopen([name '.part'],'w');assert(f>0);
 fprintf(f,'seed,route,method,K,variant,seconds,events,triggered,pingpong,rate,intPct,BER,Mbps,losPct,ber2Pct,ber3Pct,payloadLoS,payload2,payload3,gapMbps,crcMbps,avgBeamLoss,initSeconds,channelErr,lt10,gt16,path\n');
 for k=ks
  for arm=1:8
   order=[1 2 3 4 1 5 3 4];a=order(arm);c.xn=arm>4;
   if c.xn,h=hc;else,h=h0;end
   c.use3d=a==5;
   if a==1
    r=run_prob(h,sc,c,phy,k,true);assert(all(r.eventReasons==1));
   elseif a==2 || a==5,r=run_radio(h,sc,c,phy,'DIST',k,0,true);
   else,r=run_radio(h,sc,c,phy,'A3',k,2*(a-3)+1,true);end
   sn=h.TintIsac;if a==3 || a==4,sn=h.TintComm;end
   assert(all(abs(r.events(:,3)-r.events(:,2)-reshape(sn(1:r.nTriggered),[],1))<1e-9));
   [~,s0]=max(h.rsrp_cb(:,1));path=sprintf('%d-',[s0;r.events(1:r.nHO,5)]);
   q=beams(r,h,sc,c);
   if audit
    writematrix(q.bins,sprintf('pilot/b_%d_%s.csv',seed,names{a}));
    writematrix(r.events,sprintf('pilot/e_%d_%s.csv',seed,names{a}));
   end
   if a==1 && seed==983601 && k==16
    writematrix([r.rec.measurementT' r.rec.p' r.rec.upd'],'final/prob.csv');writematrix(r.events,'final/events.csv');
   end
   if c.xn
    if a==3 || a==4,versions={'legacy'};else,versions={'prior','both'};end
   else,versions={'legacy'};end
   for version=versions
    v=version{1};if strcmp(v,'legacy'),z=r.rec.segments;else,z=q.(v);end
    m=payload(z,c,pr,bank);
    assert(abs(m.capacityMbps-255.2544)<1e-6 && abs(m.scheduledBits-m.deliveredBits-m.crcLostBits-m.interruptionLostBits)<.01);
    ok=z(:,3)>0;dt=diff(z(ok,1:2),1,2);snr=z(ok,4);
    b=interp1(phy.snr_dB,phy.ber,min(max(snr,phy.snr_dB(1)),phy.snr_dB(end)));
    pct=100*dt'*[z(ok,5)==0 b>1e-2 b>1e-3]/sum(dt);
    if strcmp(v,'legacy'),assert(max(abs(pct-100*[r.losOut r.berOut2 r.berOut3]))<1e-6);end
    data=[r.T r.nHO r.nTriggered r.pingpong r.rate r.intPct m.BER m.throughputMbps pct m.noLOS m.b2 m.b3 m.interruptionLostBits/r.T/1e6 m.crcLostBits/r.T/1e6 q.avgLoss q.init q.err 100*dt'*[snr<10 snr>16]/sum(dt)];
    if c.xn,v=['coh_' v];end
    fprintf(f,'%d,%d,%s,%d,%s,',seed,route,names{a},k,v);fprintf(f,'%.14g,',data);fprintf(f,'%s\n',path);
   end
  end
 end
 fclose(f);movefile([name '.part'],name);fprintf('done %d %.2fs\n',seed,toc(timer));
end
end
