function st=innovation_public_state(t,s,pos,m,dtc,candidate,G,psi,spent,pending,lastProbe,veto,healthy,cfg)
st=struct('time',t,'serving',s,'position',pos,'velocity',m.velocity,'dtc',dtc,'K',cfg.innovation.K, ...
 'G',G,'psi',psi,'distanceCandidate',candidate,'spentProbeBits',spent,'pendingProbe',pending, ...
 'lastProbe',lastProbe,'vetoUntil',veto,'retentionHealthy',healthy);
st.motionReady=m.ready;
if cfg.innovation.robustMotion
 if m.ready,st.position=m.position+m.velocity*max(0,t-m.time);end
 st.positionStd=m.positionStd;st.velocityStd=m.velocityStd;st.turnRate=m.turnRate;st.turnRateStd=m.turnRateStd;
end
end
