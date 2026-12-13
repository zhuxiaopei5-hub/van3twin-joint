function res = simulate_route_improved(geo,sc,cfg,phy,algo,K,rsrpOff,record)
%SIMULATE_ROUTE_IMPROVED Use the same clock and metrics for every method.
if nargin<8, record=false; end
res=simulate_handover(geo,sc,cfg,phy,algo,K,rsrpOff,record);
end
