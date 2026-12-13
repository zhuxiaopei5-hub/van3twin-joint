function probability=innovation_point_success(x,phy)
% Algebraically identical to clamped linear interp1, with a uniform-LUT fast path.
persistent axis uniform step
knots=phy.snr_dB(:);f=1-phy.bler(:);
if isempty(axis) || ~isequal(axis,knots)
 axis=knots;step=knots(2)-knots(1);uniform=all(abs(diff(knots)-step)<=max(1,abs(step))*1e-12);
end
if ~uniform
 probability=interp1(knots,f,min(max(x,knots(1)),knots(end)),'linear');return;
end
shape=size(x);q=min(max(x(:),knots(1)),knots(end));ok=~isnan(q);probability=nan(size(q));
index=(q(ok)-knots(1))/step+1;low=min(floor(index),numel(knots)-1);fraction=index-low;
probability(ok)=f(low).*(1-fraction)+f(low+1).*fraction;probability=reshape(probability,shape);
end
