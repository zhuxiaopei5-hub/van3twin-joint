function bits=innovation_capacity(cfg,p,bank,t)
% Complete planned payload through t, with no access to future channels.
g=innovation_packet_grid(cfg,p,bank,0,t);bits=sum(g.tbs(g.finish<=t+1e-10));
end
