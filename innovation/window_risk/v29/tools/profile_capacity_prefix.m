function profile_capacity_prefix()
e=innovation_setup();rows=struct([]);
for t=[1 10 20 40]
 fast=zeros(1,80);old=fast;
 for j=1:80
  tt=tic;x=innovation_capacity(e.cfg,e.profile,e.bank,t);fast(j)=toc(tt);
  tt=tic;g=innovation_packet_grid(e.cfg,e.profile,e.bank,0,t);y=sum(g.tbs(g.finish<=t+1e-10));old(j)=toc(tt);
  assert(x==y);
 end
 row=struct('episodeTime',t,'completedBits',x,'oldMedianSeconds',median(old(11:end)),'cachedMedianSeconds',median(fast(11:end)), ...
  'speedRatio',median(old(11:end))/median(fast(11:end)),'capacityExactlyEqual',true);
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
end
folder=fullfile(e.root,'experiments/diagnostics');writetable(struct2table(rows),fullfile(folder,'capacity_prefix_profile.csv'));disp(struct2table(rows));
end
