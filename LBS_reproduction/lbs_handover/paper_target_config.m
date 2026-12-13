function cfg=paper_target_config(mode)
%PAPER_TARGET_CONFIG Original IMM core; explicit target-policy reconstruction.
% 'aligned_only': closest direction-aligned target, original PTC decisions.
% 'guarded': observed-motion consistency plus independent paper DTC recovery.
if nargin<1,mode='guarded';end
assert(ismember(mode,{'aligned_only','guarded'}));cfg=paper_repro_config();
cfg.target.mode=mode;
cfg.target.motionWindow=.8;
cfg.target.minimumHalfSpan=.25;
cfg.target.minimumSpeed=2;
cfg.target.maximumHeadingStd=deg2rad(20);
cfg.target.turnAngle=deg2rad(6);
cfg.target.turnChange=deg2rad(2);
cfg.target.confidenceZ=2.326347874;
cfg.target.corridorWidth=cfg.roadWidth;
cfg.target.directionCone=deg2rad(35);
cfg.target.currentBearingCone=pi/2;
cfg.target.turnHold=.8;
cfg.target.maximumTurnCommit=3;
cfg.target.completedTurnCone=deg2rad(20);
end
