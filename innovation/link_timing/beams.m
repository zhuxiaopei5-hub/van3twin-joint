function out=beams(r,h,sc,c)
% Offline evaluation only: all serving decisions have already occurred.
s=r.rec.segments;b=r.rec.beams;ok=s(:,3)>0;
l=1+floor((s(ok,1)+1e-10)/c.dT);g=s(ok,3);
ix=sub2ind([sc.nG h.nb],g,l);p=sc.gNBpsi(g);
a=b(ok,1)-p;e=b(ok,2);init=~isfinite(a);
assert(isequal(size(b,1),size(s,1)) && all(b(b(:,4)>0,4)==s(b(:,4)>0,3)));
% No tracker at a link start: both methods use the same acquisition codebook.
ii=h.codebookBestBeam(ix(init));
a(init)=sc.codebookAngles(1,ii);e(init)=sc.codebookAngles(2,ii);
w=upa_steering(a,e,c.NgNB);
H=reshape(h.h_snr,16,[]);old=10*log10(max(abs(sum(double(H(:,ix)).*w,1)).^2,1e-10));
a=a';e=e';p=p';yaw=reshape(h.hd(l),1,[]);
az=h.txaz(:,ix);el=h.txel(:,ix);ar=h.raz(:,ix)-yaw;er=h.rel(:,ix);
tx=dotupa(a,e,az,el,4);
% Reciprocal direction for UE steering, 2x2 panel on vehicle heading axis.
rx=conj(dotupa(a+p+pi-yaw,-e,ar,er,2));
alt=10*log10(max(abs(sum(h.rx(:,ix).*tx.*rx,1)).^2,1e-10));
% Cross-check sign, conjugation and normalization with original receiver.
z=zeros(1,numel(ix));
ref=conj(dotupa(z,z,ar-ar(1,:),er-er(1,:),2));
ctrl=10*log10(max(abs(sum(h.rx(:,ix).*tx.*ref,1)).^2,1e-10));
assert(max(abs(ctrl-old))<.01);
% Compare beam to actual departure only as a diagnostic.
pos=reshape(h.pos(:,1,:),2,[]);dp=pos(:,l)-sc.gNB(g,1:2)';
ta=atan2(dp(2,:),dp(1,:))-p;te=atan2(c.hUE-sc.gNB(g,3)',hypot(dp(1,:),dp(2,:)));
loss=-10*log10(max(abs(dotupa(a,e,ta,te,4)).^2,1e-12));
out.prior=s;out.prior(ok,4)=old;out.both=s;out.both(ok,4)=alt;
out.avgLoss=mean(loss);out.maxLoss=max(loss);out.init=sum(diff(s(ok,1:2),1,2).*init);
out.err=max(abs(ctrl-old));out.bins=[s(ok,1:3),old(:),alt(:),loss(:),double(init)];
end
function v=dotupa(az,el,theta,phi,n)
ex=exp(1i*pi*(sin(az).*cos(el)-sin(theta).*cos(phi)));
ey=exp(1i*pi*(sin(el)-sin(phi)));
v=(1+ex).*(1+ey)/4;
if n==4,v=v.*(1+ex.^2).*(1+ey.^2)/4;end
end
