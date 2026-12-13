function groups=test_throughput_profiles()
%TEST_THROUGHPUT_PROFILES Independent packet reference and explicit counterexamples.
cfg=throughput_audit_config();profiles=throughput_profiles(cfg);bank=struct([]);groups=0;
for g=[1 2],for j=1:4
 lengths=[6 10 14 14];[~,~,phy]=throughput_pdsch(cfg,g,lengths(j),j==4);
 phy.snr_dB=[-2;16];phy.ber=[.01;.01];phy.bler=[.1;.1];phy.rawBer=[.02;.02];
 if isempty(bank),bank=repmat(phy,2,4);else,bank(g,j)=phy;end
end,end
base=find([profiles.isPriorReference]);assert(numel(profiles)==24 && numel(base)==1);
assert(nnz(profiles(base).dMask)==28 && nnz(profiles(base).sMask)==0);
groups=passed(groups,'24 predeclared profiles and unchanged 28-slot prior reference');
trace=[0 .020 1 10 1 .01 .1 1];
for p=profiles
 m=account_throughput_profile(trace,cfg,p,bank);
 expected=(nnz(p.dMask)*bank(p.cdmGroups,3).tbs);
 if p.specialDLSymbols>0,j=find([6 10 14]==p.specialDLSymbols);expected=expected+nnz(p.sMask)*bank(p.cdmGroups,j).tbs;end
 expected=expected+nnz(p.ssbMask)*bank(p.cdmGroups,4).tbs;
 assert(abs(m.scheduledBits-expected)<1e-5 && abs(m.deliveredBits-.9*expected)<1e-5);
end
groups=passed(groups,'D and S packet capacities use their own TBS and exact masks');
old=account_paper_resources(trace,cfg,bank(2,3));m=account_throughput_profile(trace,cfg,profiles(base),bank);
assert(abs(m.throughputMbps-old(1).throughputMbps)<1e-8 && abs(m.BER-old(1).BER)<1e-12);
groups=passed(groups,'legacy accounting agrees exactly for full-slot D-only profile');
assert(abs(m.correctBitRateMbps/m.capacityMbps-.99)<1e-12 && abs(m.throughputMbps/m.capacityMbps-.9)<1e-12);
groups=passed(groups,'correct bits in failed CRC blocks are distinct from delivered payload');
assert(abs(m.onDurationNormalizedMbps-2*m.throughputMbps)<1e-8 && abs(m.windowNormalizedMbps-4*m.throughputMbps)<1e-8);
groups=passed(groups,'wall time, DRX-on time and PDSCH-window denominators remain separate');
p=profiles(find(strcmp({profiles.name},'on_reuse_cdm2_s6')));p.dMask(:)=false;p.sMask(:)=false;p.sMask(8)=true;
tau=bank(2,1).allocatedSymbolFractionBySlot(8)*cfg.slot;t0=7*cfg.slot;
trace=[0 t0+tau+.000001 1 10 1 .01 .1 1;t0+tau+.000001 .020 0 NaN 0 NaN NaN 0];
m=account_throughput_profile(trace,cfg,p,bank);assert(m.transmittedSBlocks==1);
groups=passed(groups,'handover in guard or uplink after completed S PDSCH preserves its block');
trace=[0 t0+tau/2 1 10 1 .01 .1 1;t0+tau/2 .020 0 NaN 0 NaN NaN 0];
m=account_throughput_profile(trace,cfg,p,bank);assert(m.transmittedSBlocks==0 && m.interruptionLostBits==bank(2,1).tbs);
groups=passed(groups,'handover during S PDSCH discards its entire transport block');
trace=[0 t0+tau/2 1 10 1 .01 .1 1;t0+tau/2 .020 2 10 1 .01 .1 1];
m=account_throughput_profile(trace,cfg,p,bank);assert(m.transmittedSBlocks==0);
groups=passed(groups,'cell change cannot splice a short S block');
trace=[0 t0+tau-.000001 1 10 1 .01 .1 1];m=account_throughput_profile(trace,cfg,p,bank);assert(m.scheduledBits==0);
trace(2)=t0+tau+.000001;m=account_throughput_profile(trace,cfg,p,bank);assert(m.scheduledBits==bank(2,1).tbs);
groups=passed(groups,'partial capture counts a short S block only after its last allocated symbol');
rng(36206);cuts=sort([0 rand(24,1)'*.061 .061]);cells=randi([0 3],numel(cuts)-1,1);trace=zeros(numel(cells),8);
for j=1:numel(cells)
 if cells(j)>0,trace(j,:)=[cuts(j) cuts(j+1) cells(j) 10 1 .01 .1 1];
 else,trace(j,:)=[cuts(j) cuts(j+1) 0 NaN 0 NaN NaN 0];end
end
for p=profiles
 m=account_throughput_profile(trace,cfg,p,bank);b=brutePackets(trace,cfg,p,bank);
 assert(abs(m.scheduledBits-b(1))<1e-5 && abs(m.attemptedBits-b(2))<1e-5 && abs(m.deliveredBits-b(3))<1e-4);
end
groups=passed(groups,'independent packet enumeration agrees under random mid-slot changes');
split=zeros(size(trace,1)*2,8);
for j=1:size(trace,1),mid=mean(trace(j,1:2));split(2*j-1,:)=trace(j,:);split(2*j,:)=trace(j,:);split(2*j-1,2)=mid;split(2*j,1)=mid;end
for p=profiles
 a=account_throughput_profile(trace,cfg,p,bank);b=account_throughput_profile(split,cfg,p,bank);
 assert(abs(a.deliveredBits-b.deliveredBits)<1e-4 && abs(a.attemptedBits-b.attemptedBits)<1e-5);
end
groups=passed(groups,'arbitrary segmentation leaves packet delivery invariant');
assert(bank(1,3).tbs~=bank(2,3).tbs && bank(2,1).tbs~=bank(2,3).tbs);
assert(numel(bank(2,1).dmrsSymbols)==1 && numel(bank(2,2).dmrsSymbols)==2);
groups=passed(groups,'short-allocation DMRS placements and independent PHY identities are checked');
for g=[1 2]
 assert(bank(g,4).tbs==bank(g,3).tbs && bank(g,4).G==bank(g,3).G-3840 && bank(g,4).reservedRE==960);
end
groups=passed(groups,'SSB reservation removes960RE from G and keeps standard MCS-based TBS');
p=profiles(strcmp({profiles.name},'on_ssb_prb_cdm1_s6'));
assert(~any(p.dMask & p.ssbMask) && nnz(p.dMask)==55 && nnz(p.ssbMask)==1 && nnz(p.sMask)==8);
groups=passed(groups,'one SSB-sharing PDSCH replaces one full D block without double counting');
fprintf('THROUGHPUT_PROFILE_TESTS_PASSED groups=%d\n',groups);
end

function groups=passed(groups,name)
groups=groups+1;fprintf('PASS %s\n',name);
end

function value=brutePackets(trace,cfg,p,bank)
T=trace(end,2);value=zeros(1,3);
for q=0:floor(T/cfg.slot)
 idx=mod(q,160)+1;phy=[];
 if p.dMask(idx),phy=bank(p.cdmGroups,3);
 elseif p.sMask(idx),phy=bank(p.cdmGroups,find([6 10 14]==p.specialDLSymbols));
 elseif p.ssbMask(idx),phy=bank(p.cdmGroups,4);end
 if isempty(phy),continue;end
 a=q*cfg.slot;b=a+cfg.slot*phy.allocatedSymbolFractionBySlot(idx);
 if b>T+1e-10,continue;end
 value(1)=value(1)+phy.tbs;
 overlap=max(0,min(b,trace(:,2))-max(a,trace(:,1)));rows=overlap>1e-12;
 if ~any(rows) || any(trace(rows,3)==0) || numel(unique(trace(rows,3)))~=1,continue;end
 value(2)=value(2)+phy.tbs;value(3)=value(3)+.9*phy.tbs;
end
end
