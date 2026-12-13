function out=innovation_mask_gaps(S,gaps)
% Explicit unavailable intervals; resource-column-only flags are insufficient.
if isempty(gaps),out=S;return;end
cuts=unique([S(:,1);S(end,2);reshape(gaps.',[],1)]);cuts=cuts(cuts>=0 & cuts<=S(end,2));
out=zeros(numel(cuts)-1,8);j=1;
for k=1:numel(cuts)-1
 a=cuts(k);b=cuts(k+1);while j<size(S,1) && S(j,2)<=a+1e-11,j=j+1;end
 out(k,:)=S(j,:);out(k,1:2)=[a b];
 if any(gaps(:,1)<b-1e-11 & gaps(:,2)>a+1e-11),out(k,3:8)=[0 NaN 0 NaN NaN 0];end
end
end
