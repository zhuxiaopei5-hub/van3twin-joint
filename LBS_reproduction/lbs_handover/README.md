# Reproduction of *"Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks"*

> 阶段推进与模块决定（2026-12-06）：已补齐两个缺失控制对照，见 [DECISION_AUDIT.md](results_decision_audit/DECISION_AUDIT.md)。核心实现、识别及资源口径验收作为固定输入；两个无运动防护候选停止推进，完整组合保留为工程对照。

> 吞吐差异核查（2026-12-06）：运行 `run_throughput_experiment`。109 Mbps 的适用假设、SSB/DRX/S时隙/DMRS、独立编解码验证及全部条件重放结果见 [THROUGHPUT_ALIGNMENT.md](THROUGHPUT_ALIGNMENT.md)。

> DRX 与模块消融实验（2026-12-05）：先运行 `run_resource_validation.m`，再运行 `run_resource_experiment.m`。有效数据时隙、原文对照和消融结果见 [RESOURCE_ACCOUNTING.md](RESOURCE_ACCOUNTING.md)。

> 最新选站与恢复修正版（2026-12-05）：先运行 `run_target_validation.m`，验收通过后运行 `run_target_experiment.m`。方法、完整结果与边界见 [TARGET_REPAIR.md](TARGET_REPAIR.md)。

MATLAB R2026b (5G Toolbox + Communications Toolbox) reproduction of:
> Yunxin Li, Fan Liu, Haoqiu Xiong, Zhenkun Wang, Narengerile, and Christos Masouros,
> *"Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks,"* arXiv:2511.05195v1, Nov. 2025.

---

## 1. Quick Start

Open `/home/zxp/.gemini/antigravity/scratch/lbs_handover` as your active workspace (or `cd` into it in MATLAB) and run:

```matlab
run('run_target_validation.m')                     % Independent wrong-target/recovery validation
run('run_target_experiment.m')                     % Guarded original-core full-route comparison
run('run_paper_validation.m')                      % Original equations + declared local axes: frozen independent validation
run('run_paper_routes.m')                          % Original six-state full-route experiment, validation gated
run('L3_link/verify_paper_phy.m')                   % Independent direct NR decoding, with no skipped high-SNR trials
run('run_six_validation.m')                        % Frozen holdout gates for geometric extension
run('run_six_routes.m')                            % Gated six-route synthetic + OSM evaluation
run('tests/test_core.m')                           % Deterministic regression checks
run('run_core_reference.m')                        % Six-state block/recognition validation (results_paper_alignment/)
run('run_all.m')                                   % Adapted-model synthetic sweep (results_corrected/)
run('run_all_osm.m')                               % Adapted-model OSM sweep (results_osm_corrected/)
run('improvements/run_improvement_experiments.m')  % CR-LBS evaluation & ablations (results_imp_corrected/)
run('L1_interruption/run_L1.m')                    % Standalone L1 interruption-time breakdown & PRACH sensitivity
run('L3_link/verify_direct_phy.m')                 % Slot-level 5G Toolbox PDSCH + LDPC waveform cross-check
```

The original-equation continuation, parameter provenance and remaining numerical gaps are documented in [ORIGINAL_REPRODUCTION.md](ORIGINAL_REPRODUCTION.md). Its results are under `results_original_reference/`. The earlier geometric extension and its outputs remain separate.

The subsequent wrong-target and recovery correction is documented in [TARGET_REPAIR.md](TARGET_REPAIR.md), with results under `results_target_repair/`. It retains the original six-state filter and adds declared motion-consistency guards plus distance-counter recovery; it is an engineering supplement to Algorithm 2.

To run from a Linux terminal in batch mode:
```bash
cd /home/zxp/.gemini/antigravity/scratch/lbs_handover
/usr/local/MATLAB/R2026b/bin/matlab -batch "run('run_all.m')"
```

---

## 2. Directory Structure & Paper Mapping

| File | Paper Section / Equation | Description |
|---|---|---|
| `lbs_config.m` | Tables I & II | Central configuration separating `[PAPER]` constants from `[ASSUMED]` parameters |
| `L1_interruption/interruption_model.m` | Sec. III-B, IV-D, Table I | Slot-accurate (`DDDDDDDSUU`, `0.125 ms` @ `120 kHz`) HO interruption model |
| `L1_interruption/run_L1.m` | Fig. 7 (inset) | 100k-trial Monte-Carlo interruption distribution & PRACH periodicity sensitivity |
| `common/build_scenario.m` | Sec. V, Fig. 1 | 9 roadside gNBs (street-level & rooftop), 3x3 urban building blocks, 6 trajectories |
| `common/route_trajectory.m` | Sec. V | Constant-speed (`40 s`) trajectories with circular intersection turn fillets |
| `common/los2d.m` | Sec. II & V | 2D Liang-Barsky building-blockage Line-of-Sight test |
| `common/upa_steering.m` | Eq. (3) | Exact Kronecker-product UPA steering vector (`4x4` gNB, `2x2` UE) |
| `L2_tracking/kf_polar.m` | Sec. IV-B, Eq. (5)–(6) | 4D linear Kalman Filter (`[\theta, \phi, d, v]^T`) for Distance-based HO |
| `L2_tracking/imm_ekf.m` | Adaptation of Sec. IV-C | Four-state coordinated-turn IMM-EKF with optional mixing ablation |
| `L2_tracking/paper_imm_ekf.m` | Eq. (9)–(21), with declared recursion closure | Six-state reference with immutable common prediction and four-observation block averaging |
| `L2_tracking/six_geom_ekf.m` | Declared geometric extension | Constrained six-component state with physical velocity, raw radar updates and global kinematics |
| `L2_tracking/six_intent.m` | Declared geometric extension | Causal entry direction and orientation-invariant maneuver confidence, separate from IMM curvature probability |
| `run_six_validation.m` | Independent validation protocol | Three new geometries, eight rotations, both gNB sides, two noise levels, frozen implementation hashes |
| `run_six_routes.m` | Validation-gated extension evaluation | Six routes x 20 seeds x six thresholds on synthetic and OSM scenes; paired A3/DIST controls |
| `L2_tracking/precompute_route.m` | Sec. V | Paired Common Random Numbers (CRN) generator across routes and seeds |
| `L2_tracking/simulate_route.m` | Alg. 1, Alg. 2, Event A3 | Coupled protocol state machine + beamforming + PHY performance evaluator |
| `L3_link/calibrate_nr_phy.m` | Sec. III-A, V, Table II | 5G Toolbox `nrPDSCH` + `DMRS` (Type A, addPos=1) + `nrDLSCH` LDPC (`r=0.658`) LUT |
| `L3_link/mimo_channel_gain.m` | Eq. (1), (3), (4) | `K=4` multipath MIMO channel (`1` LoS + `3` NLoS) with ISAC vs 8-beam codebook |
| `L3_link/verify_direct_phy.m` | Sec. V | Direct slot-by-slot waveform decoding verification along Route 6 |
| `common/build_osm_scenario.m` | Sec. V, Fig. 1(a)-(b) | Real Shenzhen Bao'an OSM road network, 9 roadside gNBs, and 6 branching routes |
| `L3_link/precompute_osm_raytrace.m` | Sec. II & V | 35 GHz 3D SBR + corner-diffraction ray-tracing cache builder on `data/baoan.osm` |
| `L2_tracking/precompute_route_osm.m` | Sec. II & V | Multi-ray UPA channel builder from cached 3D `comm.Ray` paths |
| `run_all_osm.m` | Adaptation of Sec. V-A & V-B | Monte-Carlo sweep on real Bao'an OSM (`results_osm_corrected/`) |
| `run_all.m` | Adaptation of Sec. V-A & V-B | Monte-Carlo sweep on synthetic street-canyon grid (`results_corrected/`) |

---

## 3. Parameters Assumed (Omitted in Paper)

Because arXiv:2511.05195 does not publish exact gNB coordinates, transmit power, or filter noise matrices, the following physically standard values are set in `lbs_config.m`:

1. **Scenario geometry**: 2x2 four-way urban intersections (`140 m` block spacing, `12 m` street width, building corners set back `2 m` from road edge), 9 roadside gNBs at `8–22 m` heights, vehicle speed `12 m/s` (`43.2 km/h`), 6 routes of `40 s` each passing 3 intersections.
2. **Radio link budget**: 3GPP TR 38.901 UMi-Street Canyon LoS/NLoS path loss at `35 GHz`, per-gNB transmit power `23.5 dBm`, UE noise figure `9 dB`, spatially correlated shadow fading (`3.5 dB` LoS / `7.8 dB` NLoS), `K = 4` paths (`Ricean K = 12 dB` in LoS; scatterer-dominated in NLoS).
3. **Codebook baseline**: `4 (azimuth) x 2 (elevation) = 8` UPA beams per gNB panel, swept once per `20 ms` SSB burst (`5.5%` DL resource overhead in Comm-only vs `0%` periodic beam-sweeping overhead in ISAC).
4. **Sensing CRB scaling**: Baseline radar measurement std `(0.3 deg, 0.3 deg, 0.3 m, 0.2 m/s)` at `50 m`, variance scaling with `(d / 50 m)^4` per monostatic radar SNR.
5. **PRACH periodicity**: Drawn uniformly from `{10, 20, 40} ms` (paper specifies PRACH Configuration Index `70–88` with periodicity `"e.g., 10 to 40 ms"`).

---

## 4. Technical Notes & Implementation Findings

- **Matched-filter conjugate in Eq. (1) & Eq. (4)**: With steering vector $\mathbf{a}(\bm{\theta})$ defined using positive phase exponents in Eq. (3), achieving unit array gain $|\mathbf{a}^H(\bm{\theta})\mathbf{f}_n| = 1$ requires Hermitian inner product $\mathbf{a}^H(\bm{\theta})\mathbf{f}_n$ (equivalent to $\mathbf{f}_n = \mathbf{a}^*(\hat{\bm{\theta}}_{n|n-1})$ in $\mathbf{a}^T\mathbf{f}_n$).
- **Probability model**: `PROB` implements a four-state Cartesian coordinated-turn adaptation. `PROB_PAPER` uses the printed six-state equations with a common prediction for all observations in a block and Eq. (21)'s average of per-observation fused states. `paper_imm_ekf` exposes causal `begin/observe/finish` operations. It reports singularities and negative-x domain violations explicitly. See `PAPER_ALIGNMENT.md` for state definitions, the unresolved angular sign consistency, declared covariance/state carry-forward assumptions and held-out recognition results. Main sweep scripts still use the labeled four-state adaptation.
- **Core recognition validation**: `run_core_reference.m` runs 900 physical trajectories over the default reference and four controls, saving per-trial metrics, confusion matrices and probability traces. `LBS_CORE_SEEDS` overrides the default 20 independent noise seeds per geometry. The default printed/block reference achieved 154/180 final classifications in the three declared test geometries; straight classification remains weak. Run `tests/test_paper_block.m` for nine additional block, integration and information-isolation regression groups.
- **Global geometric extension**: `PROB6_GEOM` replaces projected radial velocity with inferred physical velocity, uses constrained angular geometry and separate causal maneuver confidence. This six-component representation has four independent Cartesian kinematic degrees of freedom at fixed height. It preserves `PROB_PAPER` as the printed reference. The extension passed 2,880 paired transformation cases (all three final recalls 100% in the specified test set), both noise levels/sides, with no sustained pre-maneuver false turns. These cases reuse paired noise across rotations/layouts; they are not 2,880 independent noise trials. See `SIX_GLOBAL_PROTOCOL.md` for the frozen split and gates.
- **Full-route gate**: `run_six_routes.m` requires a passed independent `results_six_validation/validation/validation.mat`, at least ten held-out seeds and matching actual implementation hashes. It saves all scenes and thresholds in `results_six_routes/`, including per-scene metrics, a route-stratified paired bootstrap comparison at K=16 and representative Route 6 traces. `LBS_NMC` overrides the default 20 seeds per route; a different count has a separate output folder. The extension's results are explicitly labeled and do not replace the printed-equation reference.
- **IMM mixing**: the optional mixing branch calculates every model's initial state from an immutable copy of the previous states/covariances. Its regression check is in `tests/test_core.m`.
- **Clock and statistics**: samples use `geo.measOffsets`, handover events use exact trigger/command/completion timestamps, and throughput integrates successful payload time over the same connection segments. Channel matrices are held constant within each existing 20 ms channel block.
- **Available information**: tracking starts from noisy observations and a radial-only velocity with declared uncertainty. Initial and post-handover beams use causal estimates. `CRLBS` obtains candidate-SNR observations through probes with explicit delivery delay and serving-resource time cost in `cfg.probe`.
- **Stress noise**: `apply_dynamic_blockage(..., 'matched')` scales reported R consistently (default). Pass `'mismatched'` to explicitly test covariance mismatch.
- **Validation and archives**: run `run('tests/test_core.m')` for deterministic regression checks. Corrected main runs save to `results_corrected/`, `results_osm_corrected/`, and `results_imp_corrected/`. MAT files include configuration, source/asset hashes, and per-run results. `LBS_NMC` can override seed count for a diagnostic run.

- **Plugging in Real OSM Buildings**: Export a `~600 m x 600 m` region around Bao'an Stadium (`22.5562 N, 113.8842 E`) from [openstreetmap.org](https://www.openstreetmap.org) to `data/baoan.osm`, then call `osm_raytrace_demo('data/baoan.osm')`.
