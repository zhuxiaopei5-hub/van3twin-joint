function groups=test_certificate_age_scope(e)
c=e.cfg;G=[-20 0 8;20 0 8];psi=[0;pi];
m=struct('ready',true,'position',[0;0],'velocity',[10;0], ...
 'time',5,'positionStd',.1,'velocityStd',.1,'turnRate',0,'turnRateStd',0);
b=predict_link_belief('init',2,c);b.time(:)=4.2;b.delivery(:)=4.205;
b.position(:)=0;b.variance(:)=1;b.fastVariance(:)=1;b.lastSNR(:)=40;
for g=1:2,b.mean(g)=40-innovation_nominal_snr(m.position,G(g,:),psi(g),c);end
old=c;old.innovation.separateCertificateAge=false;
previous=innovation_link_certificate(5,1,2,m,b,G,psi,old,e.profile,e.bank);
fixed=innovation_link_certificate(5,1,2,m,b,G,psi,c,e.profile,e.bank);
assert(previous.allowed && ~fixed.allowed && fixed.age>.5);groups=1;
b.time(:)=4.6;b.delivery(:)=4.605;
fresh=innovation_link_certificate(5,1,2,m,b,G,psi,c,e.profile,e.bank);
assert(fresh.allowed && fresh.age<c.innovation.certificateMaxAge);groups=groups+1;
end
