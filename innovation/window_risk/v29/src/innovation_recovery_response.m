function d=innovation_recovery_response(f,current,neighbour)
% Choice depends on observable reports; no latent-world payoff is inspected.
source=lookup(f.sourceCurve,current(:),f.gridStart,f.gridStep);
target=lookup(f.targetCurve,neighbour(:),f.gridStart,f.gridStep);
gain=target*f.targetWeights.'-source*f.sourceWeights.';
d=struct('allowed',source(:,1)<f.qualityFraction & target(:,1)>=f.qualityFraction & gain>f.minimumGainBits, ...
 'gainLowerBits',gain,'sourceUpper',source(:,1),'targetLower',target(:,1));
end
function y=lookup(curve,x,start,step)
q=min(max((x-start)/step+1,1),size(curve,1));low=min(floor(q),size(curve,1)-1);fraction=q-low;
y=curve(low,:).*(1-fraction)+curve(low+1,:).*fraction;
end
