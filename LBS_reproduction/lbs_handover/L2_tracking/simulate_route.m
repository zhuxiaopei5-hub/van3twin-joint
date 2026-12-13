function res = simulate_route(geo,sc,cfg,phy,algo,K,rsrpOff,record)
%SIMULATE_ROUTE Run the shared causal event-based handover simulation.
if nargin<8, record=false; end
res=simulate_handover(geo,sc,cfg,phy,algo,K,rsrpOff,record);
end
