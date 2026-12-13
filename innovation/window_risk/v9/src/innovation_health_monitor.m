function state=innovation_health_monitor(cmd,varargin)
% Causal retention validity, using only delivered serving-quality reports.
switch cmd
 case 'init'
  state=struct('cell',0,'time',[],'success',[],'lastId',0,'known',false,'poor',false,'fraction',NaN);
 case 'observe'
  [state,r,serving,cfg,p,bank]=varargin{:};
  if ~r.valid || ~strcmp(r.type,'serving') || r.cell~=serving,return;end
  if state.cell~=serving,state=innovation_health_monitor('init');state.cell=serving;end
  if r.id<=state.lastId,return;end
  phy=bank(p.cdmGroups,3);x=min(max(r.snr,phy.snr_dB(1)),phy.snr_dB(end));
  probability=1-interp1(phy.snr_dB,phy.bler,x,'linear');
  state.time(end+1)=r.acquiredTime;state.success(end+1)=probability;state.lastId=r.id;
  n=max(2,round(cfg.innovation.qualityWindow/cfg.innovation.servingPeriod));
  keep=max(1,numel(state.time)-n+1):numel(state.time);state.time=state.time(keep);state.success=state.success(keep);
  state.known=numel(keep)==n && state.time(end)-state.time(1)<=(n+.1)*cfg.innovation.servingPeriod;
  state.fraction=mean(state.success);state.poor=state.known && state.fraction<cfg.innovation.qualityCapacityFraction;
 otherwise,error('lbs:HealthCommand','Unknown health monitor operation');
end
end
