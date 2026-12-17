function build_survey(w,n)
% Run from innovation/link_timing with addpath('tools').
if ~isfolder('survey/raw'),mkdir('survey/raw');end
if ~isfolder('survey/split'),mkdir('survey/split');end
[c,sc,rt,phy,pr,bank]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
assert(c.handover.minInterval==0 && c.T_prepISAC==.005 && pr.period==.02 && c.slot==.000125 && isequal(c.measOffsets,(0:3)*.00125));
seeds=reshape(983000+(100:100:600)'+(1:20),1,[]);
if w==1
 masks=[pr.dMask pr.sMask pr.ssbMask];writematrix(double(masks),'survey/raw/masks.csv');
 for j=[1 3 4]
  u=bank(1,j);writematrix([u.snr_dB(:) u.bler(:) u.ber(:) repmat(u.tbs,numel(u.ber),1)],sprintf('survey/raw/table%d.csv',j));
 end
end
for seed=seeds(w:n:end)
 tic;c.sceneSeed=seed;route=floor(mod(seed,1000)/100);base=sprintf('survey/raw/s%d',seed);
 h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,route,seed),sc),c),sc,c);
 pos=reshape(h.pos(:,1,:),2,[])';snr=zeros(h.nb,sc.nG);
 if mod(seed,100)==1,writematrix(pos,sprintf('survey/split/positions%d.csv',route));end
 for g=1:sc.nG
  t=(0:h.nb-1)'*c.dT;d=pos-sc.gNB(g,1:2);
  aa.rec.segments=[t t+c.dT g+0*t zeros(h.nb,5)];
  aa.rec.beams=[atan2(d(:,2),d(:,1)) atan2(c.hUE-sc.gNB(g,3),hypot(d(:,1),d(:,2))) t*0 g+0*t];
  b=beams(aa,h,sc,c);snr(:,g)=b.both(:,4);
 end
 assert(all(isfinite(snr),'all'));f=fopen([base '.bin'],'w','ieee-le');fwrite(f,snr','double');fclose(f);
 fprintf('survey %d %.2fs\n',seed,toc);
end
end
