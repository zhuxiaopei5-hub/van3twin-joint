function groups=test_global_windows(e)
cfg=e.cfg;cfg.innovation.horizon=.5;N=3;groups=0;
for now=[.052037 .132037 .18452]
 st=struct('time',now,'serving',1,'pastGaps',[now-.032 now-.01;now-.00009 now-.00001]);
 g=innovation_planning_grid(st,cfg,e.profile,e.bank);nt=numel(0:cfg.dT:cfg.innovation.horizon);
 prob=ones(N,2,nt,3);path=struct('segments',[0 .023 1;.023 .045 0;.045 cfg.innovation.horizon 2]);
 gap=[.015 .016];[~,outage,d]=innovation_score_path(path,g,prob,cfg,gap);
 a=[0 now 1;path.segments+[now now 0]];S=zeros(size(a,1),8);
 for j=1:size(a,1)
  cell=a(j,3);snr=100;ber=0;if cell==0,snr=NaN;ber=NaN;end
  S(j,:)=[a(j,1:2) cell snr double(cell>0) ber ber double(cell>0)];
 end
 [metric,w]=innovation_metrics(S,[st.pastGaps;gap+now],cfg,e.profile,e.bank);
 idx=g.firstWindow+(1:sum(g.fullRiskWindow));actual=w.deliveredBits(idx).';
 assert(max(abs(d.windowPayloadUpper(1,g.fullRiskWindow)-actual))<1e-5);
 threshold=cfg.innovation.qualityCapacityFraction*metric.capacityMbps*1e6*cfg.innovation.qualityWindow;
 assert(all(outage==sum(actual<threshold-1e-5)*cfg.innovation.qualityWindow));groups=groups+1;
end
st.pastGaps=[now-.01 now+.01];failed=false;
try,innovation_planning_grid(st,cfg,e.profile,e.bank);catch err,failed=strcmp(err.identifier,'lbs:FutureProtocolGap');end
assert(failed);groups=groups+1;
G=[-20 0 8;20 0 8];psi=[0;pi];m=innovation_motion('init');m.ready=true;m.time=1;m.position=[0;0];
m.velocity=[10;0];m.positionStd=.1;m.velocityStd=.1;
b=predict_link_belief('init',2,cfg);b.time(2)=.8;b.delivery(2)=.805;b.position(:,2)=[0;0];b.variance(2)=1;
b.mean(2)=30-innovation_nominal_snr([0;0],G(2,:),psi(2),cfg);
c=innovation_link_certificate(1,1,2,m,b,G,psi,cfg,e.profile,e.bank);assert(c.allowed && c.age>.12);
b.mean(2)=0-innovation_nominal_snr([0;0],G(2,:),psi(2),cfg);c=innovation_link_certificate(1,1,2,m,b,G,psi,cfg,e.profile,e.bank);assert(~c.allowed);
b.time(2)=.3;c=innovation_link_certificate(1,1,2,m,b,G,psi,cfg,e.profile,e.bank);assert(~c.allowed);
b.delivery(2)=1.1;failed=false;
try,innovation_link_certificate(1,1,2,m,b,G,psi,cfg,e.profile,e.bank);catch err,failed=strcmp(err.identifier,'lbs:FutureCertificate');end
assert(failed);groups=groups+1;
end
