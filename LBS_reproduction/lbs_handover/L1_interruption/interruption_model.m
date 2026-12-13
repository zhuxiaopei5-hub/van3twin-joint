function [T, parts] = interruption_model(mode, cfg, rng_)
%INTERRUPTION_MODEL  One random realisation of the HO interruption interval.
%   [T, parts] = interruption_model('comm'|'isac', cfg)
%   T     : total interruption time (s), from HO command to RRC Reconfig Complete
%   parts : struct with each component (s)
%
%   'comm' : classic NR handover (Sec. III-B, Fig. 3, Table I)
%            RRC -> wait periodic SSB (SMTC) -> UE processing ->
%            wait next PRACH occasion -> msgA -> msgB window -> msgB -> RRC complete
%   'isac' : sensing-assisted handover (Sec. IV-D)
%            RRC -> t-gNB sends beamformed SSB in next DL slot -> UE processing ->
%            PRACH in next UL slot -> msgA -> msgB window -> msgB -> RRC complete
%   TDD pattern DDDDDDDSUU is respected: DL signals only in D slots,
%   UL signals only in U slots (S slot treated as neither).

if nargin < 3 || isempty(rng_), rng_ = []; end %#ok<NASGU>
slot = cfg.slot;
pat  = cfg.tddPattern;
Lp   = numel(pat);

% random phases (HO command arrives at a random instant)
t0     = rand*Lp*slot;              % HO command time within a TDD period
phiSSB = rand*cfg.SMTC;             % SSB burst offset of t-gNB
P      = cfg.PRACHperiods(randi(numel(cfg.PRACHperiods)));
phiRO  = rand*P;                    % PRACH occasion offset

t = t0;
parts = struct();

% 1) RRC processing
t = t + cfg.T_RRC;               parts.RRC = cfg.T_RRC;

% 2) synchronisation (SSB)
tb = t;
switch mode
    case 'comm'
        tS = nextPeriodic(t, phiSSB, cfg.SMTC);
        tS = nextSlotOfType(tS, 'D', pat, slot);
    case 'isac'
        tS = nextSlotOfType(t, 'D', pat, slot);   % on-demand beamformed SSB
    otherwise
        error('unknown mode');
end
t = tS + slot;                    parts.SSB = t - tb;

% 3) UE processing
t = t + cfg.T_proc;               parts.proc = cfg.T_proc;

% 4) wait for PRACH occasion + msgA
tb = t;
switch mode
    case 'comm'
        tR = nextPeriodic(t, phiRO, P);
        tR = nextSlotOfType(tR, 'U', pat, slot);
        % optional extra wait for the RO associated with the chosen SSB
        for k = 1:randi([0 cfg.n_ROassocMax])
            tR = nextSlotOfType(tR + slot, 'U', pat, slot);
        end
    case 'isac'
        tR = nextSlotOfType(t, 'U', pat, slot);    % immediate PRACH
end
t = tR + cfg.n_msgA*slot;         parts.PRACH = t - tb;

% 5) msgB (RAR) within response window, DL slot
tb = t;
kWin = randi([1 cfg.n_msgBwin]);
tB = nextSlotOfType(t + (kWin-1)*slot, 'D', pat, slot);
t = tB + cfg.n_msgB*slot;         parts.msgB = t - tb;

% 6) RRC Reconfiguration Complete (UL)
tb = t;
tC = nextSlotOfType(t, 'U', pat, slot);
t = tC + cfg.n_RRCcomplete*slot;  parts.RRCcomplete = t - tb;

T = t - t0;
end

% ------------------------------------------------------------------------
function tn = nextPeriodic(t, phi, P)
% first time >= t of the form phi + k*P
tn = phi + ceil((t - phi)/P - 1e-12)*P;
end

function tn = nextSlotOfType(t, type, pat, slot)
% start time of first slot of given type starting at or after t
Lp = numel(pat);
k  = ceil(t/slot - 1e-9);
for n = 0:3*Lp
    if pat(mod(k+n, Lp)+1) == type
        tn = (k+n)*slot; return;
    end
end
error('slot type %s not in pattern', type);
end
