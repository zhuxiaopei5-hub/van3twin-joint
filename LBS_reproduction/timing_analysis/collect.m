function collect(w,n,stage)
addpath('../link_validation');
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
assert(c.handover.minInterval==0 && c.T_prepISAC==.005 && pr.period==.02 && c.slot==.000125 && isequal(c.measOffsets,(0:3)*.00125));
seeds=reshape(983000+(100:100:600)'+(1:20),1,[]);
if strcmp(stage,'check'),seeds=[983101 983201 983501 983601];end
if w==1 && strcmp(stage,'check')
 masks=[pr.dMask pr.sMask pr.ssbMask];writematrix(double(masks),'raw/masks.csv');
 for j=[1 3 4]
  u=bank(1,j);writematrix([u.snr_dB(:) u.bler(:) u.ber(:) repmat(u.tbs,numel(u.ber),1)],sprintf('raw/table%d.csv',j));
 end
end
for seed=seeds(w:n:end)
 tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);base=sprintf('raw/s%d',seed);
 if isfile([base '.csv']),continue;end
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 pos=reshape(h.pos(:,1,:),2,[])';snr=zeros(h.nb,sc.nG);
 for g=1:sc.nG
  t=(0:h.nb-1)'*c.dT;d=pos-sc.gNB(g,1:2);
  aa.rec.segments=[t t+c.dT g+0*t zeros(h.nb,5)];
  aa.rec.beams=[atan2(d(:,2),d(:,1)) atan2(c.hUE-sc.gNB(g,3),hypot(d(:,1),d(:,2))) t*0 g+0*t];
  b=beams(aa,h,sc,c);snr(:,g)=b.both(:,4);
 end
 assert(all(isfinite(snr),'all'));f=fopen([base '.bin'],'w','ieee-le');fwrite(f,snr','double');fclose(f);
 f=fopen([base '.csv.part'],'w');fprintf(f,'seed,route,K,arm,Mbps,crc,gap,BER,out2,out3,times,targets,delays\n');
 for k=[16 32]
  a=run_prob(h,sc,c,phy,k,true);b=run_radio(h,sc,c,phy,'DIST',k,0,true);
  assert(a.events(1,4)==1 && b.events(1,4)==1 && a.nHO==a.nTriggered && b.nHO==b.nTriggered);
  p=a.events(:,[1 5]);d=b.events(:,[1 5]);
  [ok,idx]=ismember(p(:,2),d(:,2));assert(all(ok)&&all(diff(idx)>0)&&idx(end)==size(d,1));
  extra=setdiff(1:size(d,1),idx);assert(isempty(extra)|| (numel(extra)==1 && extra==size(d,1)-1));
  T=d(idx,:);S=d;S(idx,1)=p(:,1);
  emit(f,a,h,c,sc,pr,bank,route,k,'P');emit(f,b,h,c,sc,pr,bank,route,k,'D');
  if any(diff(S(:,1))<c.T_prepISAC+reshape(h.TintIsac(1:size(S,1)-1),[],1))
   fprintf('infeasible S %d K=%d, use flagged no-op\n',seed,k);S=p;
  end
  plans={T,S,d};names={'T','S','Dtrack'};
  if ~isempty(extra)
   first=p;first(:,1)=d(1:size(p,1),1);
   keep=d;keep(1:size(p,1),1)=p(:,1);
   next=p;next(:,2)=d(1:size(p,1),2);
   plans=[plans {first,keep,next}];names=[names {'Tfirst','Sfirst','next'}];
  end
  if strcmp(stage,'check'),plans{end+1}=p;names{end+1}='identity';end
  for j=1:numel(plans)
   plan=plans{j};assert(all(diff(plan(:,1))>0));
   if isequal(plan,p) && ~strcmp(names{j},'identity'),r=a;
   elseif j==3 && isequal(plan,T),r=rT;
   else,r=forced_track(h,sc,c,phy,k,true,plan);end
   if j==1,rT=r;end
   emit(f,r,h,c,sc,pr,bank,route,k,names{j});
  end
 end
 fclose(f);movefile([base '.csv.part'],[base '.csv']);fprintf('done %d %.2f s\n',seed,toc);
end
end
function emit(f,r,h,c,sc,pr,bank,route,k,name)
z=beams(r,h,sc,c);m=payload(z.both,c,pr,bank);
assert(abs(m.capacityMbps-255.2544)<1e-6 && all(r.events(:,3)<h.T));
fprintf(f,'%d,%d,%d,%s,%.14g,%.14g,%.14g,%.14g,%.14g,%.14g,',c.sceneSeed,route,k,name,m.throughputMbps,m.crcLostBits/h.T/1e6,m.interruptionLostBits/h.T/1e6,m.BER,m.b2,m.b3);
fprintf(f,'%.12g|',r.events(:,1));fprintf(f,',');fprintf(f,'%d|',r.events(:,5));fprintf(f,',');fprintf(f,'%.17g|',h.TintIsac(1:5));fprintf(f,'\n');
end
