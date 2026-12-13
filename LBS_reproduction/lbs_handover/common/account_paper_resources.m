function metrics=account_paper_resources(segments,cfg,phy)
%ACCOUNT_PAPER_RESOURCES Slot ledger, no data during DRX-Off or SS windows.
% Input [start,end,cell,SNR,LoS,BER,BLER,legacyResource] is a causal simulator
% trace. The old constant SSB surcharge is not charged again: the frame
% explicitly reserves its SS window. TBS already accounts for DMRS/LDPC/CRC.
assert(size(segments,2)==8 && ~isempty(segments));
assert(abs(segments(1,1))<1e-10 && all(segments(:,2)>segments(:,1)));
assert(all(abs(segments(2:end,1)-segments(1:end-1,2))<1e-9));
T=segments(end,2);slot=cfg.slot;tol=1e-8;
connected=segments(:,3)>0;assert(all(isfinite(segments(connected,4:7)),'all'));
assert(all(segments(connected,6:7)>=0 & segments(connected,6:7)<=1,'all'));
% A full transport block must stay within one uninterrupted serving-cell run.
first=find([true;diff(segments(:,3))~=0]);last=[first(2:end)-1;size(segments,1)];
runId=cumsum([true;diff(segments(:,3))~=0]);
runBegin=ceil(segments(first,1)/slot-tol)*slot;
runEnd=floor(segments(last,2)/slot+tol)*slot;
a=max(segments(:,1),runBegin(runId));b=min(segments(:,2),runEnd(runId));
b=max(a,b);a(~connected)=0;b(~connected)=0;
values=segments(:,4:7);values(~connected,:)=0;
schedules=paper_resource_schedule(cfg);metrics=struct([]);
horizon=floor(T/slot+tol)*slot;
for j=1:numel(schedules)
 s=schedules(j);weights=max(0,exposure(b,s)-exposure(a,s));
 eligible=sum(weights)/slot;scheduled=round(exposure(horizon,s)/slot);
 assert(abs(eligible-round(eligible))<1e-5);eligible=round(eligible);
 attempted=eligible*phy.tbs;good=sum(weights.*(1-values(:,4)))/slot*phy.tbs;
 good=min(attempted,max(0,good));errorBits=min(attempted,max(0,sum(weights.*values(:,3))/slot*phy.tbs));
 crcLost=attempted-good;interruptedLost=(scheduled-eligible)*phy.tbs;
 assert(scheduled>=eligible && abs(good+crcLost+interruptedLost-scheduled*phy.tbs)<max(1,scheduled*phy.tbs)*1e-10);
 rawWeights=max(0,exposure(segments(:,2),s)-exposure(segments(:,1),s));rawWeights(~connected)=0;
 out2=sum(weights.*(values(:,3)>1e-2));out3=sum(weights.*(values(:,3)>1e-3));
 m=struct('profile',s.name,'isUpperBound',s.isUpperBound,'wallTime',T, ...
  'totalSlots',floor(T/slot+tol),'scheduledDataSlots',scheduled,'transmittedSlots',eligible, ...
  'lostDataSlots',scheduled-eligible,'scheduledBits',scheduled*phy.tbs,'attemptedBits',attempted, ...
  'deliveredBits',good,'crcLostBits',crcLost,'interruptionLostBits',interruptedLost, ...
  'throughputMbps',good/T/1e6,'capacityMbps',scheduled*phy.tbs/T/1e6, ...
  'BER',errorBits/max(attempted,eps),'BLER',crcLost/max(attempted,eps), ...
  'dataTime',eligible*slot,'partialSlotDiscardedDataSeconds',max(0,sum(rawWeights)-eligible*slot), ...
  'outageBER1e2Percent',100*out2/max(eligible*slot,eps), ...
  'outageBER1e3Percent',100*out3/max(eligible*slot,eps), ...
  'outageLoSPercent',100*sum(weights.*(1-values(:,2)))/max(eligible*slot,eps), ...
  'meanSNR',sum(weights.*values(:,1))/max(eligible*slot,eps), ...
  'ssbAlreadyReserved',true,'dmrsAlreadyInTBS',true);
 if attempted==0,m.BER=NaN;m.BLER=NaN;m.meanSNR=NaN;end
 if isempty(metrics),metrics=m;else,metrics(j)=m;end
end
end

function t=exposure(time,s)
% Exact cumulative duration of scheduled slots, including fractional edges.
shape=size(time);x=time(:)/s.slot;n=floor(x+1e-8);fraction=max(0,min(1,x-n));
periods=floor(n/s.slotsPerPeriod);index=mod(n,s.slotsPerPeriod)+1;
t=reshape(s.slot*(periods*s.dataSlotsPerPeriod+s.prefix(index)+fraction.*s.mask(index)),shape);
end
