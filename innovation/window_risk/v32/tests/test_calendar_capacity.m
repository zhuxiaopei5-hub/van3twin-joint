function groups=test_calendar_capacity(e)
c=e.cfg;p=e.profile;b=e.bank;
g=innovation_packet_grid(c,p,b,0,.04);ix=1:7:numel(g.finish);
times=[0 .000001 .000125 .02 .04 .1 .4 1.002037 5.123 20.012037 40.123];
for shift=[0 1 1999]
 times=[times reshape(g.finish(ix)+shift*.02+[-2e-10 -5e-11 0 5e-11 2e-10],1,[])]; %#ok<AGROW>
end
for t=times
 x=innovation_capacity(c,p,b,t);old=innovation_packet_grid(c,p,b,0,t);expected=sum(old.tbs(old.finish<=t+1e-10));
 assert(isequal(x,expected),'lbs:CalendarCapacity','Capacity differs at t=%.15g',t);
end
groups=1;
% Cache invalidation includes payload size and allocation endpoints.
changed=b;changed(p.cdmGroups,3).tbs=changed(p.cdmGroups,3).tbs+8;
changed(p.cdmGroups,3).allocatedSymbolFractionBySlot=changed(p.cdmGroups,3).allocatedSymbolFractionBySlot*.9;
for t=[.001037 .03 5.002037]
 x=innovation_capacity(c,p,changed,t);old=innovation_packet_grid(c,p,changed,0,t);
 assert(x==sum(old.tbs(old.finish<=t+1e-10)));
end
old=innovation_packet_grid(c,p,b,0,5.002037);assert(innovation_capacity(c,p,b,5.002037)==sum(old.tbs(old.finish<=5.002037+1e-10)));
groups=groups+1;
end
