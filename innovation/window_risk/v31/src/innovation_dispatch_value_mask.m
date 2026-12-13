function allowed=innovation_dispatch_value_mask(f,current,neighbour)
% Same point-quality inequalities as innovation_dispatch_quality.
current=current(:);neighbour=neighbour(:);K=numel(current);A=numel(f.switches);
source=innovation_point_success(current,f.phy);next=repmat(f.targetPoint,K,1);
if any(f.queried),next(:,f.queried)=repmat(innovation_point_success(neighbour,f.phy),1,sum(f.queried));end
healthy=source>=f.qualityFraction;
allowed=true(K,A);
legal=f.fresh & ((healthy & next>=f.qualityFraction & f.forward) | (~healthy & (1-f.interruptionFraction)*next>source+1e-10));
allowed(:,f.switches)=legal(:,f.switches);
end
