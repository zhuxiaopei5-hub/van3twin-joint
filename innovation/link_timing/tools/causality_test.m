function causality_test()
% Perturb observations strictly after 30.5 s on one development run.
[c,sc,rt,phy]=setup_lbs();c.paper.counterConvention='algorithm2';c.xn=true;c.use3d=true;
c.sceneSeed=984501;atlas=readmatrix('atlas.csv');
h=coherent(extra_times(prepare_resource_scene(make_scene(sc,rt,c,5,c.sceneSeed),sc),c),sc,c);
a=run_online(h,sc,c,phy,16,true,atlas,2);
q=round(30.5/c.dT);cut=q*c.dT;
h.measNoise(:,:,q+1:end)=-h.measNoise(:,:,q+1:end);
h.rsrpNoise(:,q+1:end)=h.rsrpNoise(:,q+1:end)-15;
h.snr_cb(:,q+1:end)=h.snr_cb(:,q+1:end)-3;
b=run_online(h,sc,c,phy,16,true,atlas,2);
past=@(x) x(x(:,1)<cut,:);
assert(~isempty(past(a.decisions)) && ~isempty(past(a.events)));
assert(isequaln(past(a.events),past(b.events)) && isequaln(past(a.decisions),past(b.decisions)));
assert(isequaln(a.rec.p(:,1:4*q),b.rec.p(:,1:4*q)));
assert(~isequaln(a.rec.observations(:,4*q+1:end),b.rec.observations(:,4*q+1:end)));
fprintf('Prefix OK: %d decisions, %d triggers, %d observations\n',size(past(a.decisions),1),size(past(a.events),1),4*q);
end
