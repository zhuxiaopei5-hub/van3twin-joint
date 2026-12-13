function [a,b,cost]=innovation_probe_slot(t,cfg,p,bank)
% Remain inside DRX On, and avoid the four sensing instants. No Off wakeup.
a=inf;b=inf;cost=inf;duration=cfg.innovation.probeDuration;
for q=ceil((t-1e-10)/cfg.slot):ceil((t+.020)/cfg.slot)
 start=q*cfg.slot;finish=start+duration;
 phase=mod(start+1e-10,cfg.resource.drxCycle);
 if phase+duration>cfg.resource.onDuration+1e-9,continue;end
 epochs=floor(start/cfg.dT)-1:ceil(finish/cfg.dT)+1;
 radar=reshape(cfg.measOffsets(:)+epochs*cfg.dT,[],1);
 if any(radar>=start-1e-10 & radar<finish-1e-10),continue;end
 a=start;b=finish;g=innovation_packet_grid(cfg,p,bank,a,b);
 cost=sum(g.tbs(g.start<b-1e-10 & g.finish>a+1e-10));return;
end
end
