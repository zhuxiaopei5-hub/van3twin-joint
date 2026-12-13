function cache=innovation_prepare_cache(cache)
% Sort model outcomes once while planning, before the report deadline.
cache.delta=cache.values-cache.base;
cache.deltaOut=cache.outages-cache.baseOut;
cache.deltaIncumbentOut=cache.outages-cache.incumbentOut;
[cache.sortedGain,cache.gainOrder]=sort(cache.values-cache.values(:,1),1);
[cache.sortedOut,cache.outOrder]=sort(-(cache.outages-cache.outages(:,1)),1);
cache.extraPenalty=max(0,cache.penalty-cache.penalty(1));
end
