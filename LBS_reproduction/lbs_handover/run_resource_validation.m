%RUN_RESOURCE_VALIDATION Frame/bit ledgers and exact legacy-policy fidelity.
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'common'),fullfile(root,'L1_interruption'),fullfile(root,'L2_tracking'),fullfile(root,'L3_link'));
cfg=paper_resource_config();revision=resource_revision(root);P=load(fullfile(root,'results','L3_phy_lut.mat'));phy=P.phy;
V=load(fullfile(root,'results_target_repair','validation','validation.mat'));
assert(V.passed && isequal(V.revision,target_revision(root)),'Earlier policy validation changed');
runResourceChecks(root);
carrier=nrCarrierConfig('SubcarrierSpacing',cfg.scs/1e3,'NSizeGrid',cfg.NRB);
pdsch=nrPDSCHConfig('Modulation','16QAM','NumLayers',1,'PRBSet',0:cfg.NRB-1);
pdsch.DMRS.DMRSTypeAPosition=2;pdsch.DMRS.DMRSAdditionalPosition=1;
[~,info]=nrPDSCHIndices(carrier,pdsch);assert(phy.tbs==nrTBS(pdsch.Modulation,pdsch.NumLayers,numel(pdsch.PRBSet),info.NREPerPRB,cfg.codeRate));
s=paper_resource_schedule(cfg);capacity=phy.tbs*[s.dataSlotsPerPeriod]/cfg.resource.period/1e6;
settings=struct('tbs',phy.tbs,'NREPerPRB',info.NREPerPRB,'codedBits',info.G,'slotSeconds',cfg.slot, ...
 'figureDataSlotsPer20ms',s(1).dataSlotsPerPeriod,'onDurationUpperSlotsPer20ms',s(2).dataSlotsPerPeriod, ...
 'alwaysActiveUpperSlotsPer20ms',s(3).dataSlotsPerPeriod,'capacityMbps',capacity, ...
 'onDurationAllSpecialUpperMbps',phy.tbs*64/cfg.resource.period/1e6, ...
 'paperProbabilityThroughputK16',253.43081411586903,'paperExceedsOnDurationUpper',253.43081411586903>capacity(2));
fprintf('RESOURCE_CAPACITY: TBS=%d, NRE/PRB=%d; figure %.6f, DRX-On upper %.6f, always-active upper %.6f Mbps\n',phy.tbs,info.NREPerPRB,capacity);
rows=struct([]);methods={'A3_1dB','A3_3dB','DIST','original','aligned','motion','recovery','full'};timer=tic;
for dataset={'synthetic','osm'}
 c=cfg;name=dataset{1};
 if strcmp(name,'synthetic'),sc=build_scenario(c);rt=[];
 else,c.speed=14;c.blockLen=165;sc=build_osm_scenario(c);rt=precompute_osm_raytrace(sc,c,fullfile(root,'results_osm','osm_raytrace_cache.mat'));end
 for route=1:6
  seed=91000+100*route+strcmp(name,'osm')*1000;
  if strcmp(name,'synthetic'),geo=precompute_route(sc,c,route,seed);else,geo=precompute_route_osm(sc,rt,c,route,seed);end
  oldChannel=geo.h_snr;geo=prepare_resource_scene(geo,sc);assert(isequal(oldChannel,geo.h_snr));
  if route==1
   a=simulate_paper_handover_target(geo,sc,c,phy,16,true);b=simulate_ablation_handover(geo,sc,c,phy,16,true);assert(isequaln(a,b),'Full-policy fidelity failed');
   cc=c;cc.target.mode='aligned_only';options=paper_resource_config('aligned');cc.ablation=options.ablation;
   a=simulate_paper_handover_target(geo,sc,cc,phy,16,true);b=simulate_ablation_handover(geo,sc,cc,phy,16,true);assert(isequaln(a,b),'Aligned-policy fidelity failed');
   legacy=c;legacy.resource.a3MeasurementPhase=0;legacy.resource.holdCodebook=false;
   for alg={'A3','DIST'}
    a=simulate_route(geo,sc,legacy,phy,alg{1},16,1,true);b=simulate_resource_baseline(geo,sc,legacy,phy,alg{1},16,1,true);assert(isequaln(a,b),'Legacy baseline fidelity failed');
   end
   fprintf('PASS exact full, aligned, A3 and DIST legacy fidelity %s\n',name);
  end
  for method=methods
   r=evaluate_resource_method(geo,sc,c,phy,method{1},16,true);m=r.resources(1);
   assert(abs(r.connectedTime+r.Tint-r.T)<1e-7 && all(isfinite([m.throughputMbps m.BER])) && m.throughputMbps<=m.capacityMbps+1e-9);
   for k=1:numel(r.resources)
    mm=r.resources(k);assert(abs(mm.deliveredBits+mm.crcLostBits+mm.interruptionLostBits-mm.scheduledBits)<max(1,mm.scheduledBits)*1e-10);
   end
   if startsWith(method{1},'A3') && ~isempty(r.events)
    assert(all(abs(mod(r.events(:,1)-c.resource.a3MeasurementPhase+c.dT/2,c.dT)-c.dT/2)<1e-8),'A3 used unavailable SS measurement');
   end
   if startsWith(method{1},'A3')
    lastBeam=geo.codebookBestBeam(:,1);
    for block=1:geo.nb
     assert(isequal(r.rec.codebookBeamAtBlock(:,block),lastBeam),'A3 used an unavailable codebook beam');
     if r.rec.ssAvailable(block),lastBeam=geo.codebookBestBeam(:,block);end
    end
    boundaries=[r.rec.segments(:,1);r.T];assert(all(ismembertol((0:geo.nb)'*c.dT,boundaries,1e-10)),'Channel-block boundary was skipped');
   end
   row=struct('dataset',string(name),'route',route,'seed',seed,'method',string(method{1}),'BER',m.BER, ...
    'throughputMbps',m.throughputMbps,'capacityMbps',m.capacityMbps,'transmittedSlots',m.transmittedSlots,'lostDataSlots',m.lostDataSlots,'handovers',r.nHO);
   if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<SAGROW>
  end
  fprintf('RESOURCE_VALIDATION %s route=%d/%d %.1fs\n',name,route,6,toc(timer));
 end
end
passed=true;unitGroups=58;integration=struct2table(rows);out=fullfile(root,'results_resource_ablation','validation');if ~exist(out,'dir'),mkdir(out);end
metadata=struct('scope','Frozen radio/filter parameters; literal figure resource budget and incremental ablations', ...
 'origin','PDSCH starts at0; SS window10-15ms; A3 measurement available15ms', ...
 'boundSemantics','on_duration_upper and always_active_upper ignore SSB overhead and are not author configurations', ...
 'oldPolicyRevision',target_revision(root),'protocol',jsondecode(fileread(fullfile(root,'assets','paper_reference','resource_protocol.json'))));
save(fullfile(out,'validation.mat'),'passed','unitGroups','integration','revision','cfg','settings','metadata');writetable(integration,fullfile(out,'integration_cases.csv'));
fid=fopen(fullfile(out,'settings.json'),'w');fprintf(fid,'%s\n',jsonencode(settings,PrettyPrint=true));fclose(fid);
fprintf('RESOURCE_VALIDATION_COMPLETE passed=1 units=%d integration=%d\n',unitGroups,height(integration));

function runResourceChecks(root)
run(fullfile(root,'tests','test_core.m'));run(fullfile(root,'tests','test_paper_block.m'));run(fullfile(root,'tests','test_six_global.m'));
run(fullfile(root,'tests','test_paper_reconstruction.m'));run(fullfile(root,'tests','test_target_policy.m'));run(fullfile(root,'tests','test_paper_resources.m'));
end
