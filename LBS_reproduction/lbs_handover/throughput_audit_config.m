function cfg=throughput_audit_config()
%THROUGHPUT_AUDIT_CONFIG Frozen conditional audit, not author-supplied settings.
cfg=paper_resource_config();
cfg.throughputAudit.version='2026-12-06-v1';
cfg.throughputAudit.cdmGroups=[2 1];
cfg.throughputAudit.specialLengths=[0 6 10];
cfg.throughputAudit.modes={'split','on_reuse','on_ssb_prb','always_active'};
cfg.throughputAudit.snrGrid=(-2:.5:16)';
cfg.throughputAudit.calibrationTrials=40;
cfg.throughputAudit.validationSNR=[8 9 9.5 10 11 13];
cfg.throughputAudit.validationTrials=80;
cfg.throughputAudit.nMC=20;
cfg.throughputAudit.ssReservedSlot=80; % t=10ms, conservative full-slot SSB reservation
cfg.throughputAudit.decoderIterations=15;
cfg.throughputAudit.ssbReservation='split reserves full 5ms; alternatives reserve one full serving SSB slot';
cfg.throughputAudit.selection='All enumerated profiles reported; no configuration selected by closeness to Fig.9';
end
