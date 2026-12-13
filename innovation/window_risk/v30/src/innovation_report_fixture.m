function cache=innovation_report_fixture(cfg,p,bank)
% Largest report-action shape from a public synthetic fixture.
q=linspace(-2,2,48).';A=8;
cache=struct('currentLatent',8+q,'currentNoise',2,'neighbourLatent',13+q,'neighbourNoise',2, ...
 'values',100e6+(q+(0:A-1))*1e6,'outages',zeros(48,A),'penalty',zeros(1,A),'allowed',[true(1,A-1) false], ...
 'base',100e6+q*1e6,'baseOut',zeros(48,1),'incumbentOut',zeros(48,1));
cache.fallback=innovation_fallback_cache(cfg,p,bank,cfg.innovation.fadingPriorStd,cfg.innovation.fadingPriorStd,A);
cache=innovation_prepare_cache(cache);
end
