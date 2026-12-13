function r=innovation_quality_headroom(b,site,t,G,psi,cfg,p,bank)
% Public delivered reports only; proactively detect a fragile service window.
c=cfg.innovation;r=struct('atRisk',false,'lowerWindowFraction',NaN,'meanWindowFraction',NaN);
if ~isfinite(b.time(site)) || t-b.time(site)>c.servingMaxAge,return;end
assert(b.delivery(site)<=t+1e-10,'lbs:FutureRiskTrigger','Undelivered quality in proactive trigger');
N=c.worlds;blocks=round(c.qualityWindow/cfg.dT);
persistent key zs zf
k=[N blocks c.sampleSeed];if isempty(key)||~isequal(key,k)
 stream=RandStream('mt19937ar','Seed',c.sampleSeed+293);a=randn(stream,N/2,1);f=randn(stream,N/2,blocks);
 zs=[a;-a];zf=[f;-f];key=k;
end
mu=b.mean(site)+innovation_nominal_snr(b.position(:,site),G(site,:),psi(site),cfg);
level=sqrt(b.variance(site)+c.levelProcessDBPerSqrtSecond^2*max(0,t-b.time(site)));
snr=mu+level*zs+sqrt(b.fastVariance(site))*zf;phy=bank(p.cdmGroups,3);
prob=1-interp1(phy.snr_dB,phy.bler,min(max(snr,phy.snr_dB(1)),phy.snr_dB(end)),'linear');
window=mean(prob,2);r.meanWindowFraction=mean(window);
r.lowerWindowFraction=innovation_lower_tail(window,ones(N,1)/N,c.riskTailFraction);
r.atRisk=r.lowerWindowFraction<c.qualityCapacityFraction;
end
