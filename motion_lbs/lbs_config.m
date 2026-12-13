function cfg = lbs_config()
%LBS_CONFIG  Parameters for reproducing "Look Before Switch" (arXiv:2511.05195).
%   Values marked [PAPER] are taken from the paper (Table I/II, Sec. III-V).
%   Values marked [ASSUMED] are not given in the paper and were chosen by us;
%   change them here and re-run.

%% ---------------- PHY / frame ----------------
cfg.fc        = 35e9;          % [PAPER] carrier frequency (Hz)
cfg.scs       = 120e3;         % [PAPER] subcarrier spacing (Hz)
cfg.slot      = 1e-3/(cfg.scs/15e3);   % 0.125 ms slot @120 kHz
cfg.NRB       = 208;           % [PAPER]
cfg.Qm        = 4;             % [PAPER] 16QAM
cfg.codeRate  = 0.658;         % [PAPER]
cfg.tddPattern = 'DDDDDDDSUU'; % [PAPER] 10-slot TDD pattern
cfg.NgNB      = [4 4];         % [PAPER] gNB UPA 4x4
cfg.NUE       = [2 2];         % [PAPER] UE UPA 2x2
cfg.nCodebook = 8;             % [PAPER] codebook size, comm-only baseline

%% ---------------- Timing ----------------
cfg.dT        = 20e-3;         % [PAPER] prediction interval = SS burst period
cfg.nMeasPerBlock = 4;         % [PAPER] 4 radar measurements per block
cfg.measOffsets = (0:cfg.nMeasPerBlock-1)*1.25e-3; % [ASSUMED] actual observation timestamps
cfg.SMTC      = 20e-3;         % [PAPER]
cfg.Tsim      = 40;            % [PAPER] max simulation time per route (s)

%% ---------------- Interruption-time components (Table I/II) -------------
cfg.T_RRC        = 10e-3;      % [PAPER] RRC processing delay
cfg.T_proc       = 5e-3;       % [PAPER] UE processing (Table II)
cfg.n_msgA       = 1;          % [PAPER] slots
cfg.n_msgB       = 1;          % [PAPER] slots
cfg.n_msgBwin    = 4;          % [PAPER] msgB response window (slots)
cfg.n_RRCcomplete= 8;          % [PAPER] slots (Table I)
% PRACH periodicity for configuration indices 70-88 (FR2, TS 38.211
% Table 6.3.3.2-4). Exact per-index values are not listed in the paper; the
% paper only says "e.g. 10 to 40 ms". [ASSUMED] draw uniformly from this set.
cfg.PRACHperiods = [10 20 40]*1e-3;
% Extra wait for the RACH occasion associated with the selected SSB beam
% (SSB-to-RO mapping), expressed as #extra U-slots. [ASSUMED]
cfg.n_ROassocMax = 0;

%% ---------------- Handover protocol ----------------
cfg.dOffset   = 3;             % [PAPER] distance offset (m)
cfg.RSRPoffsets = [1 3];       % [PAPER] A3 offsets (dB)
cfg.TTTlist   = [0 2 4 8 16 32];   % [PAPER] TTT (x20 ms) / CTT (counts)
cfg.T_prepComm  = 15e-3;       % [ASSUMED] MR uplink + HO request/ack before HO command (A3)
cfg.T_prepISAC  = 5e-3;        % [ASSUMED] Xn HO request/ack only (no MR, sensing-based)

%% ---------------- IMM-EKF ----------------
cfg.imm.p0    = [3/4 1/8 1/8]; % [PAPER] straight / left / right
cfg.imm.Pi    = [0.90 0.05 0.05; 0.05 0.90 0.05; 0.05 0.05 0.90]; % [PAPER]
cfg.imm.turnRadius = 12;       % [ASSUMED] turn radius used in turn models (m)
cfg.imm.mixing = false;        % paper's Eq.(11)-(21) has no IMM mixing step;
                               % set true for a standard IMM (ablation)
cfg.imm.lookAhead = 60;        % [ASSUMED] look-ahead distance to pick turn-aligned gNB (m)

% The 4D coordinated-turn model is an adaptation. PROB_PAPER uses the
% literal six-state equations (9)-(10) in their stated approach geometry.
cfg.tracking.referencePeriod = 20e-3; % process-noise calibration interval
cfg.tracking.accelStd = 1;            % [ASSUMED] Cartesian acceleration std
cfg.tracking.initialVelocityStd = 15; % [ASSUMED] uncertainty of radial-only initial velocity
cfg.tracking.recedingThreshold = 0;   % [ASSUMED] positive approaching / negative receding
cfg.tracking.minHeadingSpeed = 0.5;   % [ASSUMED] minimum estimated heading speed
cfg.handover.minInterval = 0;         % [ASSUMED] no additional post-HO guard by default
cfg.probe.delay = 20e-3;              % [ASSUMED] measurement + report delivery latency
cfg.probe.duration = 1e-3;            % [ASSUMED] serving resource time consumed by a probe
cfg.probe.maxAge = 40e-3;             % [ASSUMED] age measured from probe acquisition
cfg.probe.noiseStd = 1.5;             % [ASSUMED] probe SNR noise (dB)
cfg.paper.processStd = [deg2rad(1.5);deg2rad(0.5);0.3;0.3;0.6;0.6];
cfg.paper.initialStd = [deg2rad(1);deg2rad(1);1;1;5;5];
cfg.paper.angleVariant = 'printed'; % [PAPER] preserve Eq.(9)'s plus sign
cfg.paper.measurementCovariance = 'propagated'; % [ASSUMED] J*R*J', full correlations
cfg.paper.covarianceFloor = 1e-9; % [ASSUMED] derived 6D observation has rank <=4

% [EXTENSION] Coordinate-consistent six-state tracker and causal intent.
% Physical Cartesian velocity replaces the printed radial projections.
cfg.six.accelerationDensity = 4; % continuous white-acceleration spectral std
cfg.six.minSpeed = 2;
cfg.six.entryWarmup = .8;
cfg.six.maxEntryStd = deg2rad(20);
cfg.six.headingFloor = deg2rad(2);
cfg.six.entryAdaptTime = .4;
cfg.six.rateTimeConstant = .25;
cfg.six.velocityTimeConstant = .2;
cfg.six.straightCone = deg2rad(12);
cfg.six.lockAngle = deg2rad(6);
cfg.six.completedAngle = deg2rad(35);
cfg.six.stableRate = deg2rad(8);
cfg.six.contextHold = 1.2;
cfg.six.committedHold = .5;

%% ---------------- Sensing measurement noise ----------------
% Std at reference range dRef; variance scales with (d/dRef)^4 (radar eq.)
% to mimic SNR-dependent CRB [ASSUMED, see ref. [36] of the paper].
cfg.meas.dRef     = 50;
cfg.meas.sigTheta = deg2rad(0.3);
cfg.meas.sigPhi   = deg2rad(0.3);
cfg.meas.sigD     = 0.3;       % m
cfg.meas.sigV     = 0.2;       % m/s
cfg.meas.maxScale = 25;        % cap on variance scaling

%% ---------------- Radio / channel (for RSRP & LoS) ----------------
cfg.Ptx_dBm   = 23.5;          % [ASSUMED] per-gNB transmit power (FR2 microcell)
cfg.NF_dB     = 9;             % [ASSUMED] UE noise figure
cfg.shadowStd = [3.5 7.8];     % [ASSUMED] 38.901 UMi LOS/NLOS shadowing std (dB)
cfg.shadowDcorr = 12;          % [ASSUMED] shadowing decorrelation distance (m)
cfg.hUE       = 1.5;           % UE antenna height (m)
cfg.ssbSweepOverhead = 0.055;  % [ASSUMED] fraction of DL resources used by periodic multi-beam SSB sweeping in comm-only

%% ---------------- Mobility / scenario ----------------
cfg.speed     = 12;            % [ASSUMED] vehicle speed (m/s) ~ 43 km/h
cfg.blockLen  = 140;           % [ASSUMED] intersection spacing (m), synthetic grid
cfg.roadWidth = 12;            % [ASSUMED] 2-lane urban street width (m)
cfg.nMC       = 20;            % Monte-Carlo runs per route (6*20 = 120 runs/point)
cfg.seed      = 1;
end
