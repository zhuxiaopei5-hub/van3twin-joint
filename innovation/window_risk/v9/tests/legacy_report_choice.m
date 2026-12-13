function [chosen,diagnostic]=legacy_report_choice(cache,serving,neighbour,cfg)
% Continuous joint posterior, shared by request valuation and execution.
% K observations are evaluated together; each column is one posterior.
serving=serving(:).';neighbour=neighbour(:).';N=numel(cache.currentLatent);K=numel(serving);
zCurrent=(cache.currentLatent-serving)/cache.currentNoise;
zNeighbour=(cache.neighbourLatent-neighbour)/cache.neighbourNoise;
logw=-.5*(zCurrent.^2+zNeighbour.^2);peak=max(logw,[],1);w=exp(logw-peak);w=w./sum(w,1);
ess=1./sum(w.^2,1);support=min(zCurrent.^2+zNeighbour.^2,[],1);
V=cache.values;O=cache.outages;P=cache.penalty;
means=w.'*(V-cache.base)-P;legal=(w.'*(O-cache.baseOut)<=1e-10) & (w.'*(O-cache.incumbentOut)<=1e-10);
for a=1:size(V,2)
 legal(:,a)=legal(:,a) & cache.allowed(a);
 if a>1
  gain=lower(V(:,a)-V(:,1),w,cfg.innovation.riskTailFraction)-max(0,P(a)-P(1));
  out=lower(-(O(:,a)-O(:,1)),w,cfg.innovation.riskTailFraction);
  legal(:,a)=legal(:,a) & gain.'>=0 & out.'>=-1e-10;
 end
end
means(~legal)=-inf;[~,chosen]=max(means,[],2);
invalid=~any(legal,2) | ess.'<cfg.innovation.minimumPosteriorWorlds | support.'>cfg.innovation.reportSupportSquared;
chosen(invalid)=1;
diagnostic=struct('effectiveWorlds',ess(:),'supportSquared',support(:),'fallback',invalid);
assert(numel(chosen)==K && size(w,1)==N);
end
function out=lower(x,w,alpha)
[x,ix]=sort(x);w=w(ix,:);before=[zeros(1,size(w,2));cumsum(w(1:end-1,:),1)];
take=max(0,min(w,alpha-before));out=sum(take.*x,1)/alpha;
end
