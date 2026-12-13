function diagnose_margin_v12()
% Offline only: frozen completed experiments, with explicitly labelled truth bounds.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root);e=innovation_setup();
src=fullfile(fileparts(root),'v12','experiments/pilot/v12');
out=fullfile(root,'experiments/diagnostics');cases=struct([]);allWindows=table();timer=tic;
for d=1:2
 dataset='synthetic';if d==2,dataset='osm';end
 folder=fullfile(src,[dataset '_r123456']);a=load(fullfile(folder,'checkpoint.mat'),'c');c=a.c;
 if d==1,sc=build_scenario(c);else,sc=build_osm_scenario(c);end
 expected=readtable(fullfile(folder,'per_scene_metrics.csv'),TextType='string');
 for route=1:6,for j=1:2
  seed=710000+(d-1)*12+(route-1)*2+j;
  w=load(fullfile(folder,sprintf('world_margin6_route%d_seed%d.mat',route,seed)),'geo');geo=w.geo;
  q=load(fullfile(folder,sprintf('trace_margin6_route%d_seed%d_VALUE.mat',route,seed)),'r');active=q.r;
  g=innovation_packet_grid(c,e.profile,e.bank,0,geo.T);keep=g.finish<=geo.T+c.slot*1e-8;
  fields=fieldnames(g);for k=1:numel(fields),g.(fields{k})=g.(fields{k})(keep);end
  W=c.innovation.qualityWindow;n=floor((geo.T+1e-10)/W);index=min(n+1,floor((g.finish-1e-10)/W)+1);
  threshold=c.innovation.qualityCapacityFraction*innovation_capacity(c,e.profile,e.bank,W);
  h=double(geo.h_snr);upper=reshape(10*log10(max(sum(abs(h).^2,1),1e-10)),sc.nG,geo.nb);
  truth=zeros(sc.nG,geo.nb);positions=reshape(geo.pos(:,1,:),2,geo.nb);
  for cell=1:sc.nG
   rel=[positions;repmat(c.hUE,1,geo.nb)]-sc.gNB(cell,:).';az=atan2(rel(2,:),rel(1,:))-sc.gNBpsi(cell);
   beam=upa_steering(atan2(sin(az),cos(az)),atan2(rel(3,:),vecnorm(rel(1:2,:))),c.NgNB);
   truth(cell,:)=10*log10(max(abs(sum(reshape(h(:,cell,:),size(h,1),geo.nb).*beam,1)).^2,1e-10));
  end
  oracle=blockPayload(max(upper,[],1),geo,g,c,e.profile,e.bank);
  truthPayload=zeros(numel(g.start),sc.nG);boundPayload=truthPayload;
  for cell=1:sc.nG
   truthPayload(:,cell)=blockPayload(truth(cell,:),geo,g,c,e.profile,e.bank);
   boundPayload(:,cell)=blockPayload(upper(cell,:),geo,g,c,e.profile,e.bank);
  end
  oracleWindows=accumarray(index,oracle,[n+1 1]);fixedWindows=zeros(n+1,sc.nG);geometryWindows=fixedWindows;
  for cell=1:sc.nG,fixedWindows(:,cell)=accumarray(index,boundPayload(:,cell),[n+1 1]);geometryWindows(:,cell)=accumarray(index,truthPayload(:,cell),[n+1 1]);end
  for method={'DIST','full','VALUE'}
   name=method{1};gaps=zeros(0,2);
   if strcmp(name,'VALUE'),r=active;S=r.segments;gaps=r.broker.gaps;events=r.events;
   else,r=evaluate_resource_method(geo,sc,c,e.legacyPHY,name,c.innovation.K,true);S=r.rec.segments;events=r.events;end
   [payload,crc,ho,probe,serving]=ledger(S,gaps,g,c,e.profile,e.bank);
   planned=accumarray(index,g.tbs,[n+1 1]);delivered=accumarray(index,payload,[n+1 1]);
   crcW=accumarray(index,crc,[n+1 1]);hoW=accumarray(index,ho,[n+1 1]);probeW=accumarray(index,probe,[n+1 1]);
   actualBad=delivered(1:n)<threshold-1e-5;
   ex=expected(expected.regime=="margin6" & expected.route==route & expected.seed==seed & expected.method==string(name),:);
   assert(height(ex)==1 && abs(mean(actualBad)-ex.serviceOutageFraction)<1e-10);
   assert(abs(sum(payload)/geo.T/1e6-ex.throughputMbps)<1e-8);
   connected=find(serving>0);filled=serving;filled=fillmissing(replaceZero(filled),'previous');filled=fillmissing(filled,'next');
   ideal=truthPayload(sub2ind(size(truthPayload),(1:numel(filled))',filled));
   idealWindows=accumarray(index,ideal,[n+1 1]);
   sameBound=boundPayload(sub2ind(size(boundPayload),(1:numel(filled))',filled));sameBoundWindows=accumarray(index,sameBound,[n+1 1]);
   crcOnly=planned(1:n)-crcW(1:n)<threshold-1e-5;
   protocolOnly=planned(1:n)-hoW(1:n)-probeW(1:n)<threshold-1e-5;
   rescuedWithoutProtocol=actualBad & delivered(1:n)+hoW(1:n)+probeW(1:n)>=threshold-1e-5;
   near=false(n,1);for k=1:size(events,1),near=near|((0:n-1)'*W<=events(k,3)+W & (1:n)'*W>=events(k,1)-W);end
   row=struct('dataset',string(dataset),'method',string(name),'route',route,'seed',seed,'fullWindows',n,'badWindows',sum(actualBad), ...
    'outageFraction',mean(actualBad),'crcAloneBad',sum(actualBad & crcOnly),'protocolAloneBad',sum(actualBad & protocolOnly), ...
    'combinedOnlyBad',sum(actualBad & ~crcOnly & ~protocolOnly),'protocolRescuable',sum(rescuedWithoutProtocol), ...
    'nearHandoverBad',sum(actualBad & near),'perfectPositionSameCellRescuable',sum(actualBad & idealWindows(1:n)>=threshold), ...
    'idealBeamSameCellRescuable',sum(actualBad & sameBoundWindows(1:n)>=threshold), ...
    'idealFixedSiteRescuable',sum(actualBad & max(fixedWindows(1:n,:),[],2)>=threshold), ...
    'bestGeometrySiteRescuable',sum(actualBad & max(geometryWindows(1:n,:),[],2)>=threshold), ...
    'evenInstantOracleBad',sum(actualBad & oracleWindows(1:n)<threshold), ...
    'throughputMbps',ex.throughputMbps,'handovers',ex.handovers,'pingpong',ex.pingpong,'probeCount',ex.probeCount);
   if isempty(cases),cases=row;else,cases(end+1)=row;end
   tab=table(repmat(string(dataset),n,1),repmat(string(name),n,1),repmat(route,n,1),repmat(seed,n,1),(0:n-1)'*W,actualBad, ...
    delivered(1:n),planned(1:n),crcW(1:n),hoW(1:n),probeW(1:n),near,idealWindows(1:n),sameBoundWindows(1:n),max(fixedWindows(1:n,:),[],2),max(geometryWindows(1:n,:),[],2),oracleWindows(1:n), ...
    'VariableNames',{'dataset','method','route','seed','start','bad','deliveredBits','plannedBits','crcLossBits','handoverLossBits','probeLossBits','nearHandover','perfectPositionSameCellBits','idealBeamSameCellBits','idealFixedSiteBits','bestGeometrySiteBits','instantOracleBits'});
   allWindows=[allWindows;tab];
  end
  fprintf('MARGIN_DIAG %s route%d seed%d VALUEbad%d DISTbad%d elapsed%.1f\n',dataset,route,seed,cases(end).badWindows,cases(end-2).badWindows,toc(timer));
 end,end
end
T=struct2table(cases);writetable(T,fullfile(out,'margin_case_diagnosis.csv'));writetable(allWindows,fullfile(out,'margin_window_diagnosis.csv'));
summary=struct([]);names={'badWindows','crcAloneBad','protocolAloneBad','combinedOnlyBad','protocolRescuable','nearHandoverBad','perfectPositionSameCellRescuable','idealBeamSameCellRescuable','idealFixedSiteRescuable','bestGeometrySiteRescuable','evenInstantOracleBad'};
for dataset=["synthetic" "osm" "both"],for method=["DIST" "full" "VALUE"]
 mask=T.method==method;if dataset~="both",mask=mask&T.dataset==dataset;end
 q=T(mask,:);s=struct('dataset',dataset,'method',method,'cases',height(q),'meanOutageFraction',mean(q.outageFraction));
 for k=1:numel(names),s.(names{k})=sum(q.(names{k}));end
 if isempty(summary),summary=s;else,summary(end+1)=s;end
end,end
fid=fopen(fullfile(out,'margin_diagnosis.json'),'w');fprintf(fid,'%s\n',jsonencode(struct('sourceVersion','v12','scope','Offline truth bounds only; not executable algorithms','elapsedSeconds',toc(timer),'groups',summary),PrettyPrint=true));fclose(fid);
disp(struct2table(summary));fprintf('MARGIN_DIAGNOSIS_COMPLETE cases%d windows%d\n',height(T),height(allWindows));
end
function x=replaceZero(x),x(x==0)=NaN;end
function payload=blockPayload(snr,geo,g,c,p,bank)
payload=zeros(size(g.start));times=(0:geo.nb)*c.dT;
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 x=min(max(snr,phy.snr_dB(1)),phy.snr_dB(end));prob=1-interp1(phy.snr_dB,phy.bler,x,'linear');v=[0 cumsum(prob*c.dT)];
 use=g.kind==kind;exposure=interp1(times,v,g.finish(use),'linear')-interp1(times,v,g.start(use),'linear');
 payload(use)=g.tbs(use).*exposure./(g.finish(use)-g.start(use));
end
end
function [payload,crc,ho,probe,serving]=ledger(S,gaps,g,c,p,bank)
tol=c.slot*1e-8;masked=innovation_mask_gaps(S,gaps);payload=expected(S,masked,g,c,p,bank);
baseValid=validPackets(S,g,tol);valid=validPackets(masked,g,tol);
ho=g.tbs.*~baseValid;probe=g.tbs.*(baseValid & ~valid);crc=g.tbs.*valid-payload;
row=discretize(g.start+tol,[S(:,1);S(end,2)+1e-8]);serving=S(row,3);
assert(max(abs(g.tbs-payload-crc-ho-probe))<1e-3);
end
function v=validPackets(S,g,tol)
row=discretize(g.start+tol,[S(:,1);S(end,2)+1e-8]);first=find([true;diff(S(:,3))~=0]);last=[first(2:end)-1;size(S,1)];run=cumsum([true;diff(S(:,3))~=0]);
a=S(first,1);b=S(last,2);v=S(row,3)>0 & g.start>=a(run(row))-tol & g.finish<=b(run(row))+tol;
end
function payload=expected(~,S,g,c,p,bank)
v=validPackets(S,g,c.slot*1e-8);payload=zeros(size(g.start));dt=S(:,2)-S(:,1);times=[S(:,1);S(end,2)];
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 prob=zeros(size(dt));use=S(:,3)>0;x=min(max(S(use,4),phy.snr_dB(1)),phy.snr_dB(end));prob(use)=1-interp1(phy.snr_dB,phy.bler,x,'linear');
 integ=[0;cumsum(dt.*prob)];use=v & g.kind==kind;
 exposure=interp1(times,integ,g.finish(use),'linear')-interp1(times,integ,g.start(use),'linear');payload(use)=g.tbs(use).*exposure./(g.finish(use)-g.start(use));
end
end
