function trace_limits()
% Post hoc observation only. No change to gates, algorithms or held-out data.
d=fileparts(mfilename('fullpath'));cd(fileparts(d));addpath(pwd);
assert(system('sha256sum --quiet -c verified.lock')==0);
[c,sc,rt,phy,pr,bank]=setup_lbs();
f=fopen(fullfile(d,'maxcounts.csv'),'w');
fprintf(f,'seed,K,from_s,to_s,maxCount,timeOfPeak,dominantLabel,nEligible,nResets,modelChangesAtReset,BER,Mbps\n');
for row=[961201 16 15 31.72;961509 16 28 40;961601 32 0 11;961601 16 0 11;961503 16 0 11]'
 seed=row(1);k=row(2);lo=row(3);hi=row(4);
 route=floor((seed-961000)/100);c.sceneSeed=seed;
 g=prepare_resource_scene(precompute_route_osm(sc,rt,c,route,seed),sc);
 h=extra_times(g,c); r=trace_prob(h,sc,c,phy,k,true);m=account_throughput_profile(r.rec.segments,c,pr,bank);
 z=readtable(fullfile('final',sprintf('s%d.csv',seed))); u=z(strcmp(z.method,'mapped') & z.K==k,:);
 assert(height(u)==1 && abs(m.BER-u.BER)<1e-9 && abs(m.throughputMbps-u.Mbps)<1e-7 && r.nHO==u.nHO);
 a=r.rec; t=a.measurementT; mask=t>=lo & t<hi;
 idx=find(mask);[peak,j]=max(a.counter(mask));[~,labels]=max(a.p);
 reset=find(mask(2:end) & diff(a.counter)<0 & a.counter(1:end-1)<k & a.upd(2:end))+1;
 changed=nnz(labels(reset)~=labels(reset-1));
 fprintf(f,'%d,%d,%.3f,%.3f,%d,%.6f,%d,%d,%d,%d,%.10g,%.10g\n',seed,k,lo,hi,peak,t(idx(j)),labels(idx(j)),nnz(mask&a.upd),numel(reset),changed,m.BER,m.throughputMbps);
 writematrix([t' a.upd' a.counter' a.p'],fullfile(d,sprintf('trace_%d_%d.csv',seed,k)));
end
fclose(f);disp('TRACE_REPLAY_OK');
end
