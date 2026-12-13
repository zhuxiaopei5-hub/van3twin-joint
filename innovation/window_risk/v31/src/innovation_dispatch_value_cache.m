function f=innovation_dispatch_value_cache(st,belief,actions,cfg,p,bank,delivery,acquisition,site,sourceAcquisition)
% Public-data approximation of the existing final dispatch check.
% Supplied reports change only observable SNR values, never latent payoffs.
c=cfg.innovation;A=numel(actions);forward=true(1,A);fresh=forward;point=nan(1,A);queried=false(1,A);switches=false(1,A);
ready=true;if isfield(st,'motionReady'),ready=st.motionReady;end
vs=0;if isfield(st,'velocityStd'),vs=st.velocityStd;end
for a=1:A
 if ~ismember(actions(a).kind,{'switch','recovery_switch'}),continue;end
 switches(a)=true;g=actions(a).target;at=st.time+actions(a).delay;
 if g==site,queried(a)=true;last=acquisition;else,last=belief.time(g);point(a)=innovation_point_success(belief.lastSNR(g),bank(p.cdmGroups,3));end
 fresh(a)=at-last<=c.probeMaxAge+1e-10 && at-sourceAcquisition<=c.servingMaxAge+1e-10;
 if c.returnHoldDown>0 && isfield(st,'returnProtectionUntil')
  fresh(a)=fresh(a) && at>=st.returnProtectionUntil(g)-1e-10;
 end
 direction=st.G(g,1:2)-st.G(st.serving,1:2);direction=direction/max(eps,norm(direction));
 forward(a)=~c.robustMotion || (ready && direction*st.velocity+c.confidenceZ*vs>=0);
end
f=struct('switches',switches,'queried',queried,'fresh',fresh,'forward',forward,'targetPoint',point, ...
 'phy',bank(p.cdmGroups,3),'qualityFraction',c.qualityCapacityFraction, ...
 'interruptionFraction',min(1,c.handoverInterruptionPrior/c.qualityWindow),'reportDelivery',delivery);
end
