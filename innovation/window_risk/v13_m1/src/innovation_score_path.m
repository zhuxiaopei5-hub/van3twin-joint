function [value,outage,detail]=innovation_score_path(path,g,prob,cfg,gaps)
N=size(prob,1);nt=size(prob,3);ng=size(prob,2);cell=zeros(size(g.start));tol=cfg.slot*1e-8;
for j=1:size(path.segments,1)
 s=path.segments(j,:);valid=g.start>=s(1)-tol & g.finish<=s(2)+tol;cell(valid)=s(3);
end
% A packet already being sent cannot be changed by a delayed decision.
cell(g.start<0)=g.initialCell;cell(g.knownBlocked)=0;
for j=1:size(gaps,1),cell(g.start<gaps(j,2)-tol & g.finish>gaps(j,1)+tol)=0;end
bin=min(nt,max(1,floor((g.start+1e-10)/cfg.dT)+1));
if isfield(g,'modelBin'),bin=min(nt,g.modelBin);end
nw=numel(g.prefixUpper);future=zeros(N,nw);
if isfield(cfg.innovation,'windowRiskPlanning') && cfg.innovation.windowRiskPlanning
 % Same exact packet weights, accumulated once per slot kind for all windows.
 for kind=1:3
  good=cell>0 & g.kind==kind;if ~any(good),continue;end
  index=sub2ind([ng nt],cell(good),bin(good));
  weights=sparse(index,g.windowIndex(good),g.tbs(good),ng*nt,nw);
  future=future+reshape(prob(:,:,:,kind),N,ng*nt)*weights;
 end
else
for w=1:nw
 mask=g.windowIndex==w;
 for kind=1:3
  good=mask & cell>0 & g.kind==kind;if ~any(good),continue;end
  index=sub2ind([ng nt],cell(good),bin(good));weights=accumarray(index,g.tbs(good),[ng*nt 1]);
  x=reshape(prob(:,:,:,kind),N,ng*nt);future(:,w)=future(:,w)+x*weights;
 end
end
end
value=sum(future,2);window=future+g.prefixUpper;
outage=sum(window(:,g.fullRiskWindow)<g.riskThreshold-1e-5,2)*cfg.innovation.qualityWindow;
if nargout>2,detail=struct('futurePayload',future,'prefixUpper',g.prefixUpper,'windowPayloadUpper',window,'fullMask',g.fullRiskWindow);end
end
