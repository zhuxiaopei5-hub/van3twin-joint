function out=innovation_public_predict(b,positions,times,G,psi,cfg,spread)
% Report-anchored change prediction with a public, uncertain geometry prior.
out=predict_link_belief('predict',b,positions,times,G,psi,cfg);
if ~cfg.innovation.mapPrior,return;end
[future,varFuture]=innovation_map_loss(positions,spread,G,cfg);
for g=1:size(G,1)
 if isfinite(b.time(g))
  [anchor,varAnchor]=innovation_map_loss(b.position(:,g),0,G,cfg);
  moved=vecnorm(positions-b.position(:,g));rho=exp(-moved/cfg.innovation.residualDecorrelation);
  out.mean(g,:)=out.mean(g,:)+anchor(g)-future(g,:);
  extra=max(0,varFuture(g,:)+varAnchor(g)-2*rho.*sqrt(varFuture(g,:)*varAnchor(g)));
 else
  out.mean(g,:)=out.mean(g,:)-future(g,:);extra=varFuture(g,:);
 end
 out.levelStd(g,:)=sqrt(out.levelStd(g,:).^2+extra);
end
out.std=hypot(out.levelStd,out.fadingStd);
end
