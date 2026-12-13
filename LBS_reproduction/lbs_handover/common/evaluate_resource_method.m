function r=evaluate_resource_method(geo,sc,cfg,phy,method,K,record)
%EVALUATE_RESOURCE_METHOD Same channel and core; explicit resource ledger.
if nargin<7,record=false;end
switch method
 case {'A3_1dB','A3_3dB'}
  offset=1;if strcmp(method,'A3_3dB'),offset=3;end
  r=simulate_resource_baseline(geo,sc,cfg,phy,'A3',K,offset,true);
 case 'DIST'
  r=simulate_resource_baseline(geo,sc,cfg,phy,'DIST',K,0,true);
 case 'original'
  r=simulate_paper_handover(geo,sc,cfg,phy,K,true);
 case {'aligned','motion','recovery','full'}
  options=paper_resource_config(method);c=cfg;c.target=options.target;c.ablation=options.ablation;
  r=simulate_ablation_handover(geo,sc,c,phy,K,true);
 otherwise,error('lbs:ResourceMethod','Unknown resource method');
end
r.resources=account_paper_resources(r.rec.segments,cfg,phy);
r.resourceMethod=method;r.resourceConfig=cfg.resource;
if ~record,r=rmfield(r,'rec');end
end
