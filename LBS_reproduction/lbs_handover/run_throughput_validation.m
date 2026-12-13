%RUN_THROUGHPUT_VALIDATION Fresh PHY, packet accounting and paired route checks.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'),fullfile(root,'tests'));
cfg=throughput_audit_config();revision=throughput_revision(root);bank=load_throughput_bank(root);
old=load(fullfile(root,'results_resource_ablation','validation','validation.mat'));
assert(old.passed && isequal(old.revision,resource_revision(root)),'Prior validated source changed');
newUnitGroups=test_throughput_profiles();assert(newUnitGroups==14);priorUnitGroups=old.unitGroups;
phyRows=struct([]);
for g=[1 2],for j=1:4
 ns=[6 10 14 14];suffix='';if j==4,suffix='_ssb';end
 V=load(fullfile(root,'results_throughput_alignment','phy','validation',sprintf('cdm%d_symbols%d%s.mat',g,ns(j),suffix)));
 assert_throughput_phy_config(V.cfg,cfg);assert(V.result.ofdmRoundtripError<1e-10 && V.result.nTrials==80);
 C=load(fullfile(root,'results_throughput_alignment','phy','calibration',sprintf('cdm%d_symbols%d%s.mat',g,ns(j),suffix)));
 assert(C.result.phy.tbs==V.result.phy.tbs && C.result.phy.G==V.result.phy.G);
 for si=1:numel(V.result.snrs)
  snr=V.result.snrs(si);model=interp1(C.result.phy.snr_dB,C.result.phy.bler,snr);
  observed=V.result.phy.bler(si);n=V.result.nTrials;nc=40;
  % Simultaneous conservative two-binomial compatibility check. The pseudo
  % count prevents an artificial zero variance when both estimates are 0/1.
  pooled=(model*nc+observed*n+1)/(n+nc+2);
  tolerance=3.5*sqrt(pooled*(1-pooled)*(1/n+1/nc))+1/n+1/nc;
  compatible=abs(observed-model)<=tolerance;assert(compatible,'Independent PHY validation disagrees with calibration');
  z=1.96;center=(observed+z^2/(2*n))/(1+z^2/n);
  radius=z*sqrt(observed*(1-observed)/n+z^2/(4*n^2))/(1+z^2/n);
  errors=V.result.blockBER(:,si);sorted=sort(errors); %#ok<NASGU>
  row=struct('cdmGroups',g,'dlSymbols',ns(j),'ssbReserved',j==4,'SNRdB',snr,'TBS',bank(g,j).tbs, ...
   'codedBitsG',bank(g,j).G,'NREPerPRBBeforeReservation',bank(g,j).NREPerPRB, ...
   'actualDataREPerPRB',bank(g,j).actualDataREPerPRB,'payloadToCodedBitRatio',bank(g,j).tbs/bank(g,j).G, ...
   'calibrationBLER',model,'validationBLER',observed,'BLERciLow',max(0,center-radius),'BLERciHigh',min(1,center+radius), ...
   'calibrationBER',interp1(C.result.phy.snr_dB,C.result.phy.ber,snr),'validationBER',mean(errors), ...
   'validationTrials',n,'compatible',compatible,'ofdmRoundtripError',V.result.ofdmRoundtripError);
  if isempty(phyRows),phyRows=row;else,phyRows(end+1)=row;end %#ok<SAGROW>
 end
 assert(V.result.phy.bler(end)==0,'High-SNR decoder check failed');
end,end
profiles=throughput_profiles(cfg);base=find([profiles.isPriorReference]);rows=struct([]);fidelityChecks=0;referenceChecks=0;
P=load(fullfile(root,'results','L3_phy_lut.mat'));methods={'A3_1dB','A3_3dB','DIST','original','full'};
for dataset={'synthetic','osm'}
 c=cfg;name=dataset{1};if strcmp(name,'osm'),c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));
 else,sc=build_scenario(c);rt=[];end
 for route=1:6
  seed=123000+100*route+1000*strcmp(name,'osm');
  if strcmp(name,'osm'),geo=precompute_route_osm(sc,rt,c,route,seed);else,geo=precompute_route(sc,c,route,seed);end
  geo=prepare_resource_scene(geo,sc);
  for method=methods
   r=evaluate_resource_method(geo,sc,c,P.phy,method{1},16,true);
   for profile=1:numel(profiles)
    m=account_throughput_profile(r.rec.segments,c,profiles(profile),bank);
    assert(isfinite(m.BER) && isfinite(m.throughputMbps) && m.throughputMbps<=m.capacityMbps+1e-7);
    if profile==base
     assert(abs(m.throughputMbps-r.resources(1).throughputMbps)<1e-7 && abs(m.BER-r.resources(1).BER)<1e-10);
     referenceChecks=referenceChecks+1;
    end
    row=struct('dataset',string(name),'route',route,'seed',seed,'method',string(method{1}), ...
     'profile',string(profiles(profile).name),'BER',m.BER,'throughputMbps',m.throughputMbps,'capacityMbps',m.capacityMbps);
    if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
   end
   if ismember(route,[1 6])
    alt=evaluate_resource_method(geo,sc,c,bank(1,3),method{1},16,true);
    assert(isequaln(r.events,alt.events) && r.Tint==alt.Tint && r.nHO==alt.nHO,'PHY allocation changed a control event');
    assert(isequaln(r.rec.segments(:,1:5),alt.rec.segments(:,1:5)),'PHY allocation changed the channel/connection trace');
    fidelityChecks=fidelityChecks+1;
   end
  end
  fprintf('THROUGHPUT_INTEGRATION %s route=%d/6 profiles=%d\n',name,route,numel(profiles));
 end
end
integration=struct2table(rows);phyValidation=struct2table(phyRows);passed=true;
assert(height(integration)==1440 && height(phyValidation)==48 && referenceChecks==60 && fidelityChecks==20);
out=fullfile(root,'results_throughput_alignment','validation');if ~exist(out,'dir'),mkdir(out);end
save(fullfile(out,'validation.mat'),'passed','revision','cfg','priorUnitGroups','newUnitGroups','integration','phyValidation','referenceChecks','fidelityChecks');
writetable(integration,fullfile(out,'integration.csv'));writetable(phyValidation,fullfile(out,'independent_phy.csv'));
fprintf('THROUGHPUT_VALIDATION_COMPLETE: priorUnits=%d newUnits=%d profileChecks=%d PHYconditions=%d referenceChecks=%d eventFidelity=%d\n', ...
 priorUnitGroups,newUnitGroups,height(integration),height(phyValidation),referenceChecks,fidelityChecks);
