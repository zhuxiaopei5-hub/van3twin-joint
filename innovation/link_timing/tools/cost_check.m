function cost_check()
% Check cost scale separately from all online evaluations. Interruption
% starts at slot 40 (zero based), after the five-ms preparation interval.
[c,~,~,~,p,bank]=setup_lbs();
z=readmatrix('tools/cost_samples.csv');assert(isequal(size(z),[120 6]));
d=z(:,2:end);slot=1/8000;assert(c.slot==slot && c.T_prepISAC==.005);
bits=double([p.dMask p.sMask p.ssbMask])*[bank(1,3).tbs;bank(1,1).tbs;bank(1,4).tbs];
assert(abs(sum(bits)/.020/1e6-255.2544)<1e-6);
cumulative=[0;cumsum(repmat(bits,3,1))];
lost=cumulative(41+ceil(d(:)/slot-1e-8))-cumulative(41);
fprintf('Historical average: %.6f ms interrupted, %.6f ms at nominal rate\n',mean(d(:))*1e3,mean(lost)/255254.4);
end
