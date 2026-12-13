# Six-state and four-observation alignment

Target: arXiv:2511.05195v1 and the UCL accepted manuscript, DOI 10.1109/TMC.2025.3647295, pp.7-9.

## State and geometry

The state is `[theta,phi,dx,dy,vx,vy]`. Relative positions use Eq.(7): `dx=d*cos(phi)*cos(theta)`, `dy=d*cos(phi)*sin(theta)`. The last two measurements are **projected radial velocity**, `vx=-vr*cos(phi)*cos(theta)`, `vy=-vr*cos(phi)*sin(theta)`. They are not independently observed Cartesian vehicle velocities. The observation mapping and its full analytic covariance Jacobian are in `paper_imm_ekf('measurement',...)`.

Default motion equations preserve the printed Eq.(9) plus sign and Eq.(10) `pi+atan(...)`, with minus=left and plus=right. Eq.(10) is restricted to negative x. For westbound physical test paths above the serving gNB, left means decreasing y and right means increasing y; below the gNB the velocity projection changes signs, which must be treated as a geometry control rather than relabeling the same printed model. Full-road rotation/reflection conventions are outside this restricted validation.

`minus_sign_diagnostic` changes only Eq.(9)'s angular sign to test its geometric consistency with `theta=atan2(dy,dx)`. It is not the default and is not presented as the published algorithm. `geometry_audit.csv` records the angle-versus-position discrepancy at three time steps.

## Block recursion

1. `begin`: snapshot the preceding block's per-model state, covariance and averaged probability. Predict each model once over 20 ms, add process covariance once and apply Pi once.
2. `observe`: each of the four measurements uses the same immutable prediction and model-probability prior. Compute Eq.(14)-(20) independently for that measurement. Return its fused state immediately, so a within-block decision cannot use a later observation.
3. `finish`: average the four per-sample model probabilities. Average the **per-sample probability-weighted states** for Eq.(21); this differs from multiplying separately averaged states and probabilities.
4. Model-specific states are averaged for the next model-specific prediction. **Correction after checking the public TeX source and rendered PDF on 2026-12-05:** this per-model carry is explicitly specified by the superscript on both sides of the second part of Eq.(21); it is not an unspecified choice. The averaged fused state is a reporting output, while the next prediction uses the per-model averages. Model-specific posterior covariances are averaged without dividing by the number of measurements; this covariance closure remains a declared assumption. Since propagated R depends on each noisy observation, its gain/covariance can also differ within the block.

The implementation performs ordinary arithmetic means on a common angular branch, which equal the printed mean away from the wrap boundary. Joseph-form covariance updates are algebraically equivalent to Eq.(18). No classical IMM interaction is inserted. Probability is held at its preceding-block value on approaching observations, following the receding-only use described in Sec.4.3/Fig.5.

`block` is a convenience for completed datasets. The event engine uses `begin/observe/finish` one observation at a time. Its first observation seeds acquisition once, leaving three updates in that initial block. Completed later blocks use four. A standalone recognition case provides a separate noisy observation at t=-20 ms for initialization, allowing four observations in the first evaluated block.

## Declared noise assumptions

The default augmented covariance is `J*R*J' + 1e-9*I`, preserving correlations among six quantities derived from four noisy inputs. Its rank before regularization is at most four. The paper does not give the full numerical augmented covariance, process covariance or initialization covariance. Existing process/initial noise settings are preserved, without fitting them to held-out labels. A diagonal augmented covariance is reported as a separate sensitivity control.

## Recognition experiment

`run_core_reference.m` writes `results_paper_alignment/` and evaluates physical westbound straight/left/right paths. Three fixed geometries vary speed, turn radius and relative gNB position; held-out noise seeds start at 10001. Development used only smoke seed 9001 in a separate geometry. No true position, velocity, maneuver label or turn time enters `paper_track_case`.

Computational variants use identical paired observations. The negative-y geometry control changes the physical layout while retaining paired noise draws and physical maneuver labels. Controls cover sequential elapsed-time updates, diagonal covariance, Eq.(9)'s angular sign, and negative-y geometry. All are reported; the printed/block/propagated version remains the reference regardless of their ranking.

The final-block argmax supplies the trial confusion matrix. Active-observation accuracy is scored from 0.2 s after maneuver onset on receding observations. Recognition delay requires 16 consecutive eligible observations dominated by the true class. Inactive observations reset that run. Straight cases use the same evaluation start as the paired turning cases. The model can only detect a maneuver after measurements change; this experiment does not demonstrate advance knowledge of future intent.

## Original-equation continuation, 2026-12-05

The original defaults and the earlier failed/reference results above are preserved. `paper_repro_config.m` selects a separately documented reconstruction of the unpublished noise settings. `run_paper_validation.m` and `run_paper_routes.m` use the printed six-state equations and raw IMM probabilities, with a causal local-axis convention in `paper_frame.m`. They do not call `six_geom_ekf` or `six_intent`. See [ORIGINAL_REPRODUCTION.md](ORIGINAL_REPRODUCTION.md) for the development/test split, counter ambiguity, coordinate assumptions, and numerical comparison limits.

Wilson intervals summarize independent noise repetitions within the three fixed geometries. They do not establish generalization to an arbitrary road or gNB layout. Raw per-trial metrics, representative probability traces, configuration, seeds and source/asset revision snapshots are saved for review.
