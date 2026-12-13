function cfg=paper_repro_config()
%PAPER_REPRO_CONFIG Declared reconstruction of unpublished filter settings.
% Selected on development seeds 51001:51006 and 51201:51206; equations, p0, Pi
% are unchanged. This is not an author-provided configuration.
cfg=lbs_config();
cfg.paper.processStd(3:6)=cfg.paper.processStd(3:6)*.1;
cfg.paper.initialStd=cfg.paper.initialStd*.1;
cfg.paper.measurementCovariance='propagated';
cfg.paper.covarianceTime='observation';
cfg.paper.stateCarry='per_model'; % explicit in arXiv v1 source Eq.(21)
cfg.paper.interaction='none';
cfg.paper.reconstruction='Development grid 10; first holdout failure retained; frozen before final seeds 53101:53320';
cfg.paper.counterConvention='consecutive_text';
cfg.paper.frameWindow=.8;
cfg.paper.frameWarmup=.6;
cfg.paper.frameMaxHeadingStd=deg2rad(10);
cfg.paper.frameMinSpeed=2;
cfg.paper.frameMinLongitudinal=2;
cfg.paper.frameMinCos=.02;
end
