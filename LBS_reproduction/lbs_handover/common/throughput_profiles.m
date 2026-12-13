function profiles=throughput_profiles(cfg)
%THROUGHPUT_PROFILES Fixed conditional budgets; no parameter fit to Fig.9.
N=round(cfg.resource.period/cfg.slot);assert(N==160);
k=(0:N-1)';time=k*cfg.slot;pat=cfg.tddPattern;
d=pat(mod(k,numel(pat))+1)=='D';d=d(:);
s=pat(mod(k,numel(pat))+1)=='S';s=s(:);
on=mod(time+1e-12,.010)<.005-1e-12;
pdsch=time<.005-1e-12;ss=time>=.010-1e-12 & time<.015-1e-12;
profiles=struct([]);
for mode=cfg.throughputAudit.modes
 switch mode{1}
  case 'split',window=on & pdsch;reserve=ss;
  case 'on_reuse',window=on;reserve=k==cfg.throughputAudit.ssReservedSlot;
  case 'on_ssb_prb',window=on;reserve=k==cfg.throughputAudit.ssReservedSlot;
  case 'always_active',window=true(N,1);reserve=k==cfg.throughputAudit.ssReservedSlot;
 end
 for groups=cfg.throughputAudit.cdmGroups
  for nsym=cfg.throughputAudit.specialLengths
   ssbMask=false(N,1);if strcmp(mode{1},'on_ssb_prb'),ssbMask=reserve;end
   row=struct('name',sprintf('%s_cdm%d_s%d',mode{1},groups,nsym),'mode',mode{1},'cdmGroups',groups, ...
    'specialDLSymbols',nsym,'dMask',d & window & ~reserve,'sMask',s & window & ~reserve & nsym>0, ...
    'ssbMask',ssbMask, ...
    'slot',cfg.slot,'period',cfg.resource.period,'slotsPerPeriod',N,'onMask',on,'windowMask',window, ...
    'isPriorReference',strcmp(mode{1},'split') && groups==2 && nsym==0, ...
    'isAuthorConfirmed',false,'conditional',~strcmp(mode{1},'split'), ...
    'ssReservation',nnz(d & window & reserve),'notes','All alternatives are declared assumptions; A3 scan time is not recovered from the paper');
   if isempty(profiles),profiles=row;else,profiles(end+1)=row;end %#ok<SAGROW>
  end
 end
end
end
