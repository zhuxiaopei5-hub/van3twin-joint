function groups=test_return_protocol(e)
c=e.cfg;c.innovation.horizon=3;G=[-20 0 8;20 0 8];
st=struct('time',2,'serving',1,'position',[-5;0],'velocity',[-10;0], ...
 'dtc',[0;0],'K',16,'G',G,'psi',[0;pi]);
action=struct('kind','recovery_switch','target',2,'delay',.03375,'protectionEnd',.1);
p=rollout_dist_reference(st,action,c);assert(size(p.events,1)>=2);
assert(p.events(2,1)-p.events(1,3)>=1.5-1e-10);groups=1;
% An explicit intervention may override a regular veto, but cannot override
% the separately declared returned-cell protocol protection.
st.returnProtectionUntil=[-inf;2.3];p=rollout_dist_reference(st,action,c);
assert(isempty(p.events));groups=groups+1;
% The pure DIST comparator retains its original handover timing.
st.position=[5;0];st.velocity=[10;0];st.dtc(2)=16;
st.vetoUntil=st.returnProtectionUntil;old=c;old.innovation.returnHoldDown=0;
p=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),c);
q=rollout_dist_reference(st,struct('kind','baseline','target',0,'delay',0),old);
assert(~isempty(p.events) && isequal(p.events,q.events) && p.events(1,1)<.3);groups=groups+1;
end
