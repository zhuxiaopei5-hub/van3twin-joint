function assert_throughput_phy_config(saved,cfg)
% A resource-profile addition does not invalidate an unchanged PHY calibration.
for field={'scs','NRB','Qm','codeRate'}
 assert(isequal(saved.(field{1}),cfg.(field{1})));
end
for field={'snrGrid','calibrationTrials','validationSNR','validationTrials','decoderIterations'}
 assert(isequal(saved.throughputAudit.(field{1}),cfg.throughputAudit.(field{1})));
end
end
