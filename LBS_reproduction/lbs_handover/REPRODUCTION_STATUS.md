# Current reproduction status (2026-12-04)

The engineering simulator fixes remain in place. Eleven original deterministic regression groups and nine additional six-state/block/integration groups pass. The event engine uses actual observation/event timestamps and integrates interruption/payload time over the same connection segments; channel matrices remain constant over 20 ms blocks.

## Six-state/block milestone

`PROB_PAPER` now uses printed six-state motion and projected-radial measurement equations, one common model prediction and probability prior per block, per-observation Eq.(20) posteriors, and Eq.(21)'s average of the per-observation fused states. `paper_imm_ekf` exposes causal `begin/observe/finish` operations, handles partial blocks and freezes probability on approaching observations. The first event-engine observation seeds acquisition without being reused as an update. A separate initial observation is used by the standalone validation.

`PAPER_ALIGNMENT.md` details assumptions that the paper leaves unspecified, including per-model state/covariance carry-forward, process/measurement covariance and initialization. The default keeps the printed Eq.(9) angle sign. The geometric mismatch between Eq.(7) and Eq.(9) is isolated in an explicit sign diagnostic; it has not been silently changed in the reference.

## Held-out physical recognition

`run_core_reference.m` ran 900 physical trajectories: five variants x three geometries x 20 held-out noise seeds x three maneuvers. The printed/block/correlated-covariance reference achieved 154/180 final classifications (85.56%; 95% Wilson interval 79.68%-89.95%). Straight recall was 34/60 (56.67%); left and right were each 60/60 in these fixed geometries. Active-observation accuracy was 81.34%, and 74.44% of trials produced a correct 16-consecutive-observation recognition during the evaluation window.

The sequential elapsed-time control achieved 91.11%, the diagonal-covariance control 67.22%, the angular-sign diagnostic 87.22%, and the negative-y layout control 20.56%. These controls are all reported; they do not replace the printed reference based on ranking. The test paths above the serving gNB follow the directional geometry used for interpreting Eq.(10). The negative-y control preserves physical left/right labels and exposes the lack of a general frame convention.

Outputs, including raw trial CSV, confusion matrices, geometry audit, representative traces, configurations, seeds and source/asset hashes, are in `results_paper_alignment/`. Historical `results_reference/` contains the earlier sequential diagnostic, not the current validation.

## Remaining full-paper gaps

The code-level six-state and four-observation block alignment is implemented under declared closure assumptions, and recognition has been measured. Stable three-class recognition is not established: straight recall is weak and the published directional model is geometry-sensitive. Full-road local-frame/hand-over coordinate transfer, undocumented filter/noise details, the exact scenario/channel/PHY settings and paper-figure comparisons remain to be resolved.

Main `run_all.m` / `run_all_osm.m` still evaluate the clearly labeled four-state `PROB` adaptation. This milestone has not substituted the six-state model into all main figures or established equivalence between the two models. The corrected main sweeps previously used two seeds per route and improvement runs one seed per route; those remain diagnostic outputs.

Run `tests/test_core.m`, then `tests/test_paper_block.m` for the 20 regression groups. Run `run_core_reference.m` for the reproducible held-out recognition experiment. Main scientific claims require adequate independent repetitions and matched scenario/PHY assumptions. Existing PDSCH LUT and OSM ray cache are reused with recorded hashes.

## Authorized geometric extension follow-up

`PROB6_GEOM` addresses the weak straight decision and orientation dependence with an explicit method extension. Its state is `[azimuth,elevation,worldX,worldY,physicalVx,physicalVy]`; angular geometry is constrained, so the representation has four independent Cartesian kinematic degrees of freedom at fixed height. Raw radar observations infer physical velocity over time. The original projected-velocity `PROB_PAPER` implementation and results remain unchanged.

The extension separates instantaneous IMM curvature posterior from causal maneuver-intent confidence. Entry heading is learned from estimated physical velocity, smoothed with a 0.2 s causal time constant. Direction uncertainty is integrated over a 12 degree straight cone and left/right complements, weighted by the declared initial class preference, and normalized. These direction scores are not presented as calibrated IMM posterior probabilities. All parameters were frozen after development seeds 20001-20003.

Independent validation used seeds 30001-30010, three different geometries, eight rotations, both gNB sides and nominal/doubled radar-noise standard deviations. All 2,880 transformation cases were correctly classified; each side/noise group had 100% final recall for each class, 100% turning recognition by turn completion and zero sustained pre-maneuver turn false alarms. Rotations, layouts, labels and noise scales use paired random draws; the case count is not an independent-sample count. Twenty-nine deterministic regression groups passed, including rotation/translation/reflection behavior, raw measurement and model Jacobians, truth/future isolation, block algebra, six-route integration and sensor-reanchor/context handling.

A separate regression on the historical 360 paired observations corrected all cases: on the upper-side straight group 34/60 became 60/60; on the lower-side groups, straight 37/60 and left/right 0/60 each became 60/60 each. This is a historical control, separate from the independent final validation.

Full-route evaluation is provided by `run_six_routes.m`, which checks validation pass, seed count, unit checks and actual implementation hashes before execution. It evaluates six synthetic routes and six OSM routes, normally 20 scene seeds per route, with A3 1/3dB, DIST and the geometric extension over six thresholds. Completion counts, all per-scene metrics and the preselected K=16 paired comparison are recorded in `results_six_routes/`.

The printed six-state paper model still has its previously documented limitations. A successful extension does not establish the original paper's exact numerical reproduction. Matching the author's scenario/PHY details and resolving undocumented printed-model conventions remain separate work.

The complete extension route run finished: 240 unique scene realizations across synthetic/OSM data, 120 scenes per dataset, four paired algorithms and six thresholds, giving 5,760 evaluations. Every run passed finite-metric and connected/interruption airtime checks. Full numerical results are in `results_six_routes/per_scene_metrics.csv`, with route-stratified paired comparisons in `paired_k16_summary.csv`. Plot-layout and metadata-label refreshes preserve the simulation data and implementation fingerprint.

## Original-equation continuation (2026-12-05)

The printed six-state equations now pass frozen local-axis validation: 2,880 paired cases, 99.17% final classification accuracy, recalls 97.5%/100%/100%, no pre-turn CTT16 false decisions, and all 35 regression groups. The OSM and synthetic six-route experiments add 1,440 original-equation evaluations and reuse 4,320 checked control evaluations. Published absolute curves remain unmatched; see ORIGINAL_REPRODUCTION.md and results_original_reference/routes/paper_comparison.csv. This is a reconstruction under declared missing-parameter and coordinate assumptions.

## Target selection and recovery repair (2026-12-05)

The original six-state MATLAB sources are byte-preserved. The guarded policy passed 480 paired fault-injection cases, 40 fresh route cases and 46 regression groups before 1,440 full-route evaluations. Results and limitations are in TARGET_REPAIR.md and results_target_repair/full_routes/. Motion guards and distance-counter recovery are explicit engineering additions, not an unmodified Algorithm 2.

## Resource-accounting and ablation milestone (2026-12-05)

Explicit DRX/PDSCH/TDD slot accounting and whole-transport-block delivery passed 58 regression groups, 8 exact legacy comparisons, and 96 integration evaluations across 12 new scenes. The 7,920-evaluation full experiment, 23,760 resource-profile rows and 336 published-result comparisons are complete. Incremental ablations isolate direction mapping, motion checks, distance recovery and turn commitment. The fixed-PHY resource ceilings explain which scheduling assumptions remain distinct from the published throughput. See RESOURCE_ACCOUNTING.md.

## Throughput configuration audit (2026-12-06)

The 109.0544 Mbps ceiling is specific to the prior conservative split-window reconstruction, not a uniquely mandated paper limit. Fourteen new packet checks, 48 independent PHY conditions and 1440 integration/profile checks passed. The 7200 paired method/threshold re-evaluations preserve old records exactly and produce 172800 conditional resource rows plus 2304 BER/throughput paper comparisons. Eight allocation-specific PHY tables include S-slot and 20 PRB x 4-symbol SSB reservations. All 24 profiles are retained; no configuration was selected by closeness to 253 Mbps. Actual author scheduling/statistics are not uniquely recoverable from the publication. See THROUGHPUT_ALIGNMENT.md.
