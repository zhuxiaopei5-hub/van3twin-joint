function [chosen,diagnostic]=innovation_report_choice(cache,serving,neighbour,cfg)
% One continuous selector for anticipated and actually delivered reports.
% All outcome sorting and PHY smoothing are completed by the root planner.
if ~isfield(cache,'gainOrder'),cache=innovation_prepare_cache(cache);end
serving=serving(:).';neighbour=neighbour(:).';K=numel(serving);
zCurrent=(cache.currentLatent-serving)/cache.currentNoise;
zNeighbour=(cache.neighbourLatent-neighbour)/cache.neighbourNoise;
logw=-.5*(zCurrent.^2+zNeighbour.^2);w=exp(logw-max(logw,[],1));w=w./sum(w,1);
ess=1./sum(w.^2,1);support=min(zCurrent.^2+zNeighbour.^2,[],1);
means=w.'*cache.delta-cache.penalty;
legal=(w.'*cache.deltaOut<=1e-10) & (w.'*cache.deltaIncumbentOut<=1e-10) & cache.allowed;
if isfield(cache,'dispatch')
 legal=legal & innovation_dispatch_value_mask(cache.dispatch,serving,neighbour);
end
gain=tail(cache.sortedGain,cache.gainOrder,w,cfg.innovation.riskTailFraction)-cache.extraPenalty;
out=tail(cache.sortedOut,cache.outOrder,w,cfg.innovation.riskTailFraction);
legal(:,2:end)=legal(:,2:end) & gain(:,2:end)>=0 & out(:,2:end)>=-1e-10;
means(~legal)=-inf;[~,chosen]=max(means,[],2);
invalid=~any(legal,2) | ess.'<cfg.innovation.minimumPosteriorWorlds | support.'>cfg.innovation.reportSupportSquared;
chosen(invalid)=1;evidence=false(K,1);
% A failed predictive posterior does not erase a report already paid for.
% A fresh, substantially worse DIST target can be held only briefly. This
% is an observation-based fallback, not a long-horizon posterior guarantee.
if cfg.innovation.evidenceFallback && isfield(cache,'fallback') && cache.fallback.holdIndex>0
 f=cache.fallback;
 currentLower=lookup(f.currentCurve,serving-f.currentMargin,f.gridStart,f.gridStep);
 neighbourUpper=lookup(f.neighbourCurve,neighbour+f.neighbourMargin,f.gridStart,f.gridStep);
 currentPoint=lookup(f.pointCurve,serving,f.gridStart,f.gridStep);
 evidence=invalid & currentPoint(:)>=cfg.innovation.qualityCapacityFraction & ...
  currentLower(:)>neighbourUpper(:)+1e-10;
 chosen(evidence)=f.holdIndex;
end
recovery=false(K,1);
if isfield(cache,'recovery')
 response=innovation_recovery_response(cache.recovery,serving,neighbour);
 recovery=chosen==1 & response.allowed;
 if isfield(cache,'dispatch')
  executable=innovation_dispatch_value_mask(cache.dispatch,serving,neighbour);
  recovery=recovery & executable(:,cache.recovery.actionIndex);
 end
 chosen(recovery)=cache.recovery.actionIndex;
end
diagnostic=struct('effectiveWorlds',ess(:),'supportSquared',support(:),'fallback',invalid,'evidenceHold',evidence);
diagnostic.recoveryChoice=recovery;
assert(numel(chosen)==K);
end
function out=tail(x,order,w,alpha)
[N,A]=size(order);K=size(w,2);
if K==1
 weights=w(order);before=cumsum(weights,1)-weights;
 out=sum(max(0,min(weights,alpha-before)).*x,1)/alpha;
else
 index=order+reshape((0:K-1)*N,1,1,K);weights=reshape(w(index),N,A,K);
 before=cumsum(weights,1)-weights;
 out=reshape(sum(max(0,min(weights,alpha-before)).*x,1)/alpha,A,K).';
end
end
function y=lookup(curve,x,start,step)
q=min(max((x-start)/step+1,1),numel(curve));a=min(floor(q),numel(curve)-1);r=q-a;
y=curve(a).*(1-r)+curve(a+1).*r;
end
