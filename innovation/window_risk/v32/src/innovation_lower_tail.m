function value=innovation_lower_tail(x,weights,fraction)
% Mean of the worst fraction of a finite weighted predictive distribution.
% This is a model-scenario CVaR, not a real-world coverage guarantee.
x=x(:);weights=weights(:);assert(numel(x)==numel(weights) && all(weights>=0) && fraction>0 && fraction<=1);
mass=sum(weights);assert(mass>0);weights=weights/mass;
[x,order]=sort(x);weights=weights(order);before=[0;cumsum(weights(1:end-1))];
take=max(0,min(weights,fraction-before));value=sum(take.*x)/fraction;
end
