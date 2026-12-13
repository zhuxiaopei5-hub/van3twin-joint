function f=innovation_recovery_response_cache(t,cfg,p,bank,sourceVariance,targetVariance,sourceFading,targetFading,index)
% Observable report-response rule, shared by valuation and delivered feedback.
c=cfg.innovation;x=(-60:c.quantizationDB:80).';
sourceMargin=c.confidenceZ*sqrt(max(c.servingNoiseStd^2+c.quantizationDB^2/12,sourceVariance)+c.levelProcessDBPerSqrtSecond^2*c.qualityWindow);
targetMargin=c.confidenceZ*sqrt(max(c.probeNoiseStd^2+c.quantizationDB^2/12,targetVariance)+c.levelProcessDBPerSqrtSecond^2*c.qualityWindow);
source=zeros(numel(x),3);target=source;
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 source(:,kind)=innovation_gaussian_success(x+sourceMargin,sourceFading,phy);
 target(:,kind)=innovation_gaussian_success(x-targetMargin,targetFading,phy);
end
g=innovation_packet_grid(cfg,p,bank,t,t+c.qualityWindow);tol=cfg.slot*1e-8;
keep=g.finish<=t+c.qualityWindow+tol;
dispatch=double(c.modelDispatchTiming)*c.dispatchDecisionDelay;
command=t+c.reportDecisionDelay+dispatch+cfg.T_prepISAC;finish=command+c.handoverInterruptionPrior;
before=g.finish<=command+tol;after=g.start>=finish-tol;ws=zeros(1,3);wt=ws;
for kind=1:3
 selected=keep & g.kind==kind;ws(kind)=sum(g.tbs(selected & ~before));wt(kind)=sum(g.tbs(selected & after));
end
f=struct('actionIndex',index,'gridStart',x(1),'gridStep',c.quantizationDB,'sourceCurve',source,'targetCurve',target, ...
 'sourceWeights',ws,'targetWeights',wt,'qualityFraction',c.qualityCapacityFraction,'minimumGainBits',c.minimumGainBits);
end
