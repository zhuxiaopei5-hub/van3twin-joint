function z=innovation_fast_worlds(N,G,T,seed)
% Common antithetic 20ms fading blocks for nonlinear window risk.
% These numerical integration worlds are independent of simulator channels.
assert(mod(N,2)==0);persistent key cached
k=[N G T seed];if isempty(key) || ~isequal(key,k)
 r=RandStream('mt19937ar','Seed',seed+173);a=randn(r,N/2,G,T);
 cached=cat(1,a,-a);key=k;
end
z=cached;
end
