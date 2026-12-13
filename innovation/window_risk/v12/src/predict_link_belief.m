function out=predict_link_belief(cmd,varargin)
% Separate persistent link level from block-scale fading using delivered data.
switch cmd
 case 'init'
  n=varargin{1};c=varargin{2}.innovation;
  out=struct('mean',repmat(c.priorResidualMean,n,1),'variance',repmat(c.priorResidualStd^2,n,1), ...
   'time',-inf(n,1),'delivery',-inf(n,1),'position',nan(2,n),'lastMessage',zeros(n,1), ...
   'fastVariance',repmat(c.fadingPriorStd^2,n,1),'count',zeros(n,1), ...
   'shiftCount',zeros(n,1),'shiftSign',zeros(n,1),'shiftSum',zeros(n,1),'lastSNR',nan(n,1));
 case 'update'
  [b,messages,now,G,psi,cfg]=varargin{:};c=cfg.innovation;
  for j=1:numel(messages)
   r=messages(j);assert(r.deliveryTime<=now+1e-10 && r.acquiredTime<=r.deliveryTime,'lbs:FutureMessage','Future report');
   g=r.cell;if ~r.valid || r.acquiredTime<=b.time(g)+1e-10,continue;end
   nominal=innovation_nominal_snr(r.position,G(g,:),psi(g),cfg);
   if ~isfinite(b.time(g)) || (isfield(r,'type') && strcmp(r.type,'neighbour'))
    level=r.snr;variance=r.variance+b.fastVariance(g);b.count(g)=1;
   else
    dt=r.acquiredTime-b.time(g);d0=max(4,norm([b.position(:,g);cfg.hUE]-G(g,:).'));
    d1=max(4,norm([r.position;cfg.hUE]-G(g,:).'));correction=-21*log10(d1/d0);
    prior=b.mean(g)+innovation_nominal_snr(b.position(:,g),G(g,:),psi(g),cfg)+correction;
    innovation=r.snr-prior;R=r.variance+b.fastVariance(g);
    predictedVariance=b.variance(g)+c.levelProcessDBPerSqrtSecond^2*dt;
    sigma=sqrt(predictedVariance+R);
    if abs(innovation)>c.changeSigma*sigma
     sg=sign(innovation);
     if sg==b.shiftSign(g),b.shiftCount(g)=b.shiftCount(g)+1;b.shiftSum(g)=b.shiftSum(g)+r.snr;
     else,b.shiftCount(g)=1;b.shiftSign(g)=sg;b.shiftSum(g)=r.snr;end
    else,b.shiftCount(g)=0;b.shiftSum(g)=0;b.shiftSign(g)=0;end
    if b.shiftCount(g)>=c.changeReports
     level=b.shiftSum(g)/b.shiftCount(g);variance=R;b.shiftCount(g)=0;b.shiftSum(g)=0;b.shiftSign(g)=0;
    else
     gain=predictedVariance/(predictedVariance+R);
     bounded=max(-c.changeSigma*sigma,min(c.changeSigma*sigma,innovation));level=prior+gain*bounded;
     variance=max(c.measurementVarianceFloor,(1-gain)*predictedVariance);
    end
    % Clip a level jump so it cannot become permanent high fading variance.
    if dt<=2.1*cfg.dT && isfinite(b.lastSNR(g)) && abs(innovation)<=c.changeSigma*sigma
     diff=r.snr-(b.lastSNR(g)+correction);sample=max(1,.5*diff^2-r.variance);
     alpha=1-exp(-dt/c.fadingLearningSeconds);sample=min(sample,9*max(1,b.fastVariance(g)));
     b.fastVariance(g)=max(1,(1-alpha)*b.fastVariance(g)+alpha*sample);
    end
    b.count(g)=b.count(g)+1;
   end
   b.mean(g)=level-nominal;b.variance(g)=variance;
   b.time(g)=r.acquiredTime;b.delivery(g)=r.deliveryTime;b.position(:,g)=r.position;b.lastMessage(g)=r.id;b.lastSNR(g)=r.snr;
  end
  out=b;
 case 'predict'
  [b,positions,times,G,psi,cfg]=varargin{:};c=cfg.innovation;nt=size(positions,2);ng=size(G,1);
  mu=zeros(ng,nt);levelStd=mu;fastStd=mu;age=mu;anchorSNR=nan(ng,1);anchorDistance=anchorSNR;
  for g=1:ng
   if isfinite(b.time(g))
    anchorSNR(g)=b.mean(g)+innovation_nominal_snr(b.position(:,g),G(g,:),psi(g),cfg);
    anchorDistance(g)=max(4,norm([b.position(:,g);cfg.hUE]-G(g,:).'));
   end
  end
  for j=1:nt
   nominal=innovation_nominal_snr(positions(:,j),G,psi,cfg);
   for g=1:ng
    fastStd(g,j)=sqrt(b.fastVariance(g));
    if isfinite(b.time(g))
     age(g,j)=max(0,times(j)-b.time(g));distance=norm(positions(:,j)-b.position(:,g));
     d=max(4,norm([positions(:,j);cfg.hUE]-G(g,:).'));
     mu(g,j)=anchorSNR(g)-21*log10(d/anchorDistance(g));
     spatial=c.levelSpatialStd^2*(1-exp(-2*distance/c.residualDecorrelation));
     levelStd(g,j)=sqrt(b.variance(g)+c.levelProcessDBPerSqrtSecond^2*age(g,j)+spatial);
    else
     age(g,j)=inf;mu(g,j)=nominal(g)+c.priorResidualMean;levelStd(g,j)=c.priorResidualStd;
    end
   end
  end
  out=struct('mean',mu,'std',sqrt(levelStd.^2+fastStd.^2),'levelStd',levelStd,'fadingStd',fastStd,'age',age);
 otherwise,error('lbs:BeliefCommand','Unknown belief operation');
end
end
