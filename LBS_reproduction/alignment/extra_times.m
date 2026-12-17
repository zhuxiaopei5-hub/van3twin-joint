function g=extra_times(g,c)
% Append from disjoint RNG stream. The original first 64 draws remain paired.
% A3 cannot trigger more often than once per SS burst. ISAC has 4 reports/block.
old=rng; cleanup=onCleanup(@() rng(old));
rng(10000000+c.sceneSeed,'twister');
% A completed HO needs at least T_RRC + T_proc + preparation time. No HO overlaps another.
nc=min(g.nb,1+ceil(g.T/(c.T_prepComm+c.T_RRC+c.T_proc)));
ni=min(g.nb*g.Ni,1+ceil(g.T/(c.T_prepISAC+c.T_RRC+c.T_proc)));
a=numel(g.TintComm); b=numel(g.TintIsac);
if nc>a
 g.TintComm(nc)=0;
 for j=a+1:nc,g.TintComm(j)=interruption_model('comm',c);end
end
if ni>b
 g.TintIsac(ni)=0;
 for j=b+1:ni,g.TintIsac(j)=interruption_model('isac',c);end
end
end
