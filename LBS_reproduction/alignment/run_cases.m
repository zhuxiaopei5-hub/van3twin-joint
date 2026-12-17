function run_cases(stage,worker,n)
d=fileparts(mfilename('fullpath')); cd(d);
[c,sc,rt,phy,pr,bank,root]=setup_lbs();
dev=strcmp(stage,'dev'); assert(dev || strcmp(stage,'final'));
if ~dev
 assert(isfile('verified.lock')); [status,~]=system('sha256sum -c --quiet verified.lock');assert(status==0);
end
frozen=readtable(fullfile(root,'..','reports','main_profile_all_cases.csv'));
arms={'A3_1dB','A3_3dB','original','DIST','filtered_1dB','filtered_3dB','mapped'};
if dev, runs=[40101 40201 40501 40601 40102 40202 40502 40602 40216 40203 40511]; ks=[0 16];base=40000;
else,runs=reshape(961000+(100:100:600)'+(1:20),1,[]);ks=c.TTTlist;base=961000;end
for idx=worker:n:numel(runs)
 seed=runs(idx);route=floor((seed-base)/100);c.sceneSeed=seed;
 name=fullfile(stage,sprintf('s%d.csv',seed));
 if isfile(name),continue;end
 timer=tic;g=prepare_resource_scene(precompute_route_osm(sc,rt,c,route,seed),sc);
 h=extra_times(g,c); assert(isequal(h.TintComm(1:64),g.TintComm) && isequal(h.TintIsac(1:64),g.TintIsac));
 f=fopen([name '.part'],'w'); assert(f>0);
 fprintf(f,'route,seed,method,K,seconds,nHO,rate,intPct,meanMs,pingpong,BER,Mbps,losPct,ber2Pct,ber3Pct,planned,delivered,crcLost,gapLost,path,peakGap,triggered\n');
 for k=ks
  for a=1:7
   if dev && (a==4 || (ismember(a,[3 7]) && k~=16) || (idx>8 && ~ismember(a,[3 7]))),continue;end
   switch a
    case {1,2},r=simulate_resource_baseline(g,sc,c,phy,'A3',k,2*a-1,true);
    case 3,r=simulate_paper_handover(g,sc,c,phy,k,true);
    case 4,r=run_radio(h,sc,c,phy,'DIST',k,0,true);
    case {5,6},r=run_radio(h,sc,c,phy,'A3',k,2*(a-4)-1,true);
    case 7,r=run_prob(h,sc,c,phy,k,true);assert(all(r.eventReasons==1));
   end
   if a>=4
    ts=h.TintIsac;if a==5 || a==6,ts=h.TintComm;end
    assert(all(abs(r.events(:,3)-r.events(:,2)-reshape(ts(1:r.nTriggered),[],1))<1e-9));
   end
   m=account_throughput_profile(r.rec.segments,c,pr,bank);
   assert(abs(m.capacityMbps-255.2544)<1e-6 && r.nTriggered-r.nHO<=1 && abs(r.Tint+r.connectedTime-r.T)<1e-7);
   if dev && a<=3
    u=frozen(strcmp(frozen.dataset,'osm') & strcmp(frozen.method,arms{a}) & frozen.seed==seed & frozen.K==k,:);
    assert(height(u)==1 && u.handovers==r.nHO && abs(u.BER-m.BER)<1e-9 && abs(u.throughputMbps-m.throughputMbps)<1e-7 && abs(u.wallInterruptionPercent-r.intPct)<1e-7);
   end
   [~,s0]=max(g.rsrp_cb(:,1)); path=sprintf('%d-', [s0;r.events(1:r.nHO,5)]);
   fprintf(f,'%d,%d,%s,%d,',route,seed,arms{a},k);
   fprintf(f,'%.14g,',[r.T,r.nHO,r.rate,r.intPct,1000*r.meanTint,r.pingpong,m.BER,m.throughputMbps,100*r.losOut,100*r.berOut2,100*r.berOut3,m.scheduledBits,m.deliveredBits,m.crcLostBits,m.interruptionLostBits]);
   fprintf(f,'%s,%.14g,%d\n',path,max([0;diff(r.interruptionIntervals,1,2)]),r.nTriggered);
   if k==16 && ismember(a,[3,7]) && (dev || (route==6 && seed==961601))
    writematrix([r.rec.measurementT' r.rec.p' r.rec.upd'],fullfile(stage,sprintf('prob_%d_%s.csv',seed,arms{a})));
    writematrix(r.events,fullfile(stage,sprintf('ho_%d_%s.csv',seed,arms{a})));
   end
  end
 end
 fclose(f);movefile([name '.part'],name);fprintf('done %s R%d seed %d %.2fs\n',stage,route,seed,toc(timer));
end
end
