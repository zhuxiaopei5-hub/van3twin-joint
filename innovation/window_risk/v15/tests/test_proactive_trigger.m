function groups=test_proactive_trigger(e)
c=e.cfg;G=[-20 0 8;20 0 8];psi=[0;pi];b=predict_link_belief('init',2,c);b.time(:)=1;b.delivery(:)=1.005;b.position(:)=0;
b.variance(:)=.25;b.fastVariance(:)=1;b.mean(1)=35-innovation_nominal_snr([0;0],G(1,:),psi(1),c);
h=innovation_quality_headroom(b,1,1.01,G,psi,c,e.profile,e.bank);assert(~h.atRisk && h.lowerWindowFraction>.8);groups=1;
b.mean(1)=11-innovation_nominal_snr([0;0],G(1,:),psi(1),c);b.fastVariance(1)=16;
h=innovation_quality_headroom(b,1,1.01,G,psi,c,e.profile,e.bank);assert(h.atRisk && h.lowerWindowFraction<h.meanWindowFraction);groups=groups+1;
h=innovation_quality_headroom(b,1,2,G,psi,c,e.profile,e.bank);assert(~h.atRisk);groups=groups+1;
b.delivery(1)=1.1;failed=false;try,innovation_quality_headroom(b,1,1.01,G,psi,c,e.profile,e.bank);catch ex,failed=strcmp(ex.identifier,'lbs:FutureRiskTrigger');end
assert(failed);groups=groups+1;
end
