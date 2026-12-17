function y=filter_ss(last,power,alpha)
% Only called for a completed and receivable SS window. Per-gNB dBm.
if isempty(last), y=power; else,y=last+alpha*(power-last);end
end
