function [ok,h]=observed_heading(f,entry,cfg)
h=entry;ok=false;
if numel(f.times)<8 || f.times(end)-f.times(1)<cfg.paper.frameWarmup,return;end
a=f.times<f.times(end)-cfg.target.motionWindow/2;
if nnz(a)<4 || nnz(~a)<4,return;end
delta=mean(f.positions(:,~a),2)-mean(f.positions(:,a),2);
if norm(delta)<cfg.target.minimumSpeed*(mean(f.times(~a))-mean(f.times(a))),return;end
h=atan2(delta(2),delta(1));ok=true;
end
