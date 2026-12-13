function cfg=paper_resource_config(variant)
%PAPER_RESOURCE_CONFIG Frozen policy components and explicit frame accounting.
if nargin<1,variant='full';end
assert(ismember(variant,{'original','aligned','motion','recovery','full'}));
cfg=paper_target_config();
cfg.ablation=struct('variant',variant,'motionGuard',true,'distanceRecovery',true,'turnCommit',true);
switch variant
 case 'aligned',cfg.target.mode='aligned_only';cfg.ablation.motionGuard=false;cfg.ablation.distanceRecovery=false;cfg.ablation.turnCommit=false;
 case 'motion',cfg.ablation.distanceRecovery=false;cfg.ablation.turnCommit=false;
 case 'recovery',cfg.ablation.turnCommit=false;
end
cfg.resource=struct('period',20e-3,'drxCycle',10e-3,'onDuration',5e-3, ...
 'pdschStart',0,'ssStart',10e-3,'ssDuration',5e-3,'a3MeasurementPhase',15e-3, ...
 'holdCodebook',true,'specialSlotData',false,'wholeTransportBlocks',true);
end
