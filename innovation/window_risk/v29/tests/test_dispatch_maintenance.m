function groups=test_dispatch_maintenance(e)
groups=0;phy=e.bank(e.profile.cdmGroups,3);stream=RandStream('mt19937ar','Seed',730801);
x=[-inf;phy.snr_dB(:);100*randn(stream,3000,1);inf;NaN];
a=innovation_point_success(x,phy);b=1-interp1(phy.snr_dB,phy.bler,min(max(x,phy.snr_dB(1)),phy.snr_dB(end)),'linear');
assert(max(abs(a(1:end-1)-b(1:end-1)))<1e-12 && isequaln(a(end),b(end)));groups=groups+1;
z=phy;z.snr_dB=z.snr_dB+[zeros(3,1);.03*ones(numel(z.snr_dB)-3,1)];
a=innovation_point_success(x,z);b=1-interp1(z.snr_dB,z.bler,min(max(x,z.snr_dB(1)),z.snr_dB(end)),'linear');
assert(max(abs(a(1:end-1)-b(1:end-1)))<1e-12);groups=groups+1;
c=e.cfg;c.Tsim=8;c.innovation.enforceRuntimeDeadline=false;
sc=build_scenario(c);geo=prepare_resource_scene(precompute_route(sc,c,1,700555),sc);
r=simulate_information_handover(geo,sc,c,e.legacyPHY,e.profile,e.bank,'NO_REPLAN',700555);
assert(r.dispatchCalls>0 && isempty(r.reportPlans));
if ~isempty(r.probeDecisions),assert(~any([r.probeDecisions.replanned]));end
groups=groups+1;
fprintf('V13_MAINTENANCE_KERNEL_AND_ABLATION_TESTS_PASSED groups=%d\n',groups);
end
