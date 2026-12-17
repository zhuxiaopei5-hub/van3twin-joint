function m=payload(segments,cfg,p,bank)
%ACCOUNT_THROUGHPUT_PROFILE Whole allocated PDSCH blocks, with separate S PHY.
assert(size(segments,2)==8 && ~isempty(segments) && abs(segments(1,1))<1e-10);
assert(all(segments(:,2)>segments(:,1)) && all(abs(segments(2:end,1)-segments(1:end-1,2))<1e-9));
T=segments(end,2);slot=cfg.slot;connected=segments(:,3)>0;
assert(all(isfinite(segments(connected,4:7)),'all'));
first=find([true;diff(segments(:,3))~=0]);last=[first(2:end)-1;size(segments,1)];
id=cumsum([true;diff(segments(:,3))~=0]);runStart=segments(first,1);runEnd=segments(last,2);
tail=zeros(1,4);tot=zeros(1,8);dcount=0;scount=0;ssbCount=0;
for kind=1:3
 if kind==1,mask=p.dMask;phy=bank(p.cdmGroups,3);elseif kind==2
  if p.specialDLSymbols==0,continue;end
  mask=p.sMask;index=find([6 10 14]==p.specialDLSymbols);phy=bank(p.cdmGroups,index);
 else,mask=p.ssbMask;phy=bank(p.cdmGroups,4);end
 if ~any(mask),continue;end
 fraction=phy.allocatedSymbolFractionBySlot(:);tau=slot*fraction;
 % All selected special slots have the same CP pattern within the 20ms
 % period. Other slots can be audited as separate categories if needed.
 assert(max(tau(mask))-min(tau(mask))<1e-12);duration=tau(find(mask,1));
 schedule=struct('mask',mask,'prefix',[0;cumsum(mask)],'slot',slot,'period',p.period, ...
  'N',p.slotsPerPeriod,'count',nnz(mask),'duration',duration);
 a0=ceil(runStart/slot-1e-8)*slot;
 b0=(floor((runEnd-duration)/slot+1e-8)+1)*slot;
 a=max(segments(:,1),a0(id));b=min(segments(:,2),b0(id));b=max(a,b);
 a(~connected)=0;b(~connected)=0;
 w=max(0,packetExposure(b,schedule)-packetExposure(a,schedule))/duration;
 attempted=sum(w);assert(abs(attempted-round(attempted))<1e-5);attempted=round(attempted);
 horizon=max(0,(floor((T-duration)/slot+1e-8)+1)*slot);
 planned=round(packetExposure(horizon,schedule)/duration);
 assert(planned>=attempted);
 ber=zeros(size(connected));bler=ber;snr=segments(connected,4);
 ber(connected)=interp1(phy.snr_dB,phy.ber,min(max(snr,phy.snr_dB(1)),phy.snr_dB(end)),'linear');
 bler(connected)=interp1(phy.snr_dB,phy.bler,min(max(snr,phy.snr_dB(1)),phy.snr_dB(end)),'linear');
 good=sum(w.*(1-bler))*phy.tbs;errors=sum(w.*ber)*phy.tbs;
 bits=attempted*phy.tbs;scheduled=planned*phy.tbs;
 tail=tail+[sum(w.*(ber>1e-2)),sum(w.*(ber>1e-3)),sum(w.*(~logical(segments(:,5)))),sum(w)]*phy.tbs;
 tot=tot+[scheduled bits good errors bits-good scheduled-bits attempted*duration planned*phy.G];
 if kind==1,dcount=attempted;elseif kind==2,scount=attempted;else,ssbCount=attempted;end
end
assert(abs(tot(1)-sum(tot([3 5 6])))<max(1,tot(1))*1e-9);
onTime=maskExposure(T,p.onMask,slot,p.period);
windowTime=maskExposure(T,p.windowMask,slot,p.period);
m=struct('profile',p.name,'wallTime',T,'scheduledBits',tot(1),'attemptedBits',tot(2), ...
 'deliveredBits',tot(3),'expectedErroneousBits',tot(4),'crcLostBits',tot(5),'interruptionLostBits',tot(6), ...
 'transmittedDSlots',dcount+ssbCount,'transmittedSBlocks',scount,'dataAirTime',tot(7),'ssbOverlapBlocks',ssbCount, ...
 'BER',tot(4)/max(tot(2),eps),'BLER',tot(5)/max(tot(2),eps), ...
 'throughputMbps',tot(3)/T/1e6,'capacityMbps',tot(1)/T/1e6, ...
 'correctBitRateMbps',(tot(2)-tot(4))/T/1e6,'codedBitCapacityMbps',tot(8)/T/1e6, ...
 'onDurationNormalizedMbps',tot(3)/max(onTime,eps)/1e6, ...
 'windowNormalizedMbps',tot(3)/max(windowTime,eps)/1e6, ...
 'transmissionAirTimeRateMbps',tot(3)/max(tot(7),eps)/1e6);
assert(abs(tail(4)-tot(2))<.01);
m.b2=100*tail(1)/tot(2);m.b3=100*tail(2)/tot(2);m.noLOS=100*tail(3)/tot(2);
assert(m.BER+1e-10>=(.009*m.b2+.001*m.b3)/100)
if tot(2)==0,m.BER=NaN;m.BLER=NaN;end
assert(m.throughputMbps<=m.correctBitRateMbps+1e-7 && m.correctBitRateMbps<=m.capacityMbps+1e-7);
end

function out=packetExposure(time,s)
x=time(:)/s.slot;n=floor(x+1e-8);fraction=max(0,min(1,x-n));
periods=floor(n/s.N);index=mod(n,s.N)+1;
out=reshape(s.duration*(periods*s.count+s.prefix(index))+ ...
 s.mask(index).*min(s.duration,fraction*s.slot),size(time));
end

function out=maskExposure(time,mask,slot,period)
s=struct('mask',mask,'prefix',[0;cumsum(mask)],'slot',slot,'N',numel(mask), ...
 'count',nnz(mask),'duration',slot);out=packetExposure(time,s);
assert(abs(period-slot*numel(mask))<1e-12);
end
