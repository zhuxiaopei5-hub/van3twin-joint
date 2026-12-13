# Six-state geometric extension and validation protocol

The printed `PROB_PAPER` reference is preserved. The new `PROB6_GEOM` is a declared extension: state `[azimuth,elevation,worldX,worldY,physicalVx,physicalVy]`, raw four-dimensional radar measurement, constrained angular geometry, and coordinate-independent left/right orientation. Physical velocity replaces the printed projected radial components and is inferred over time from radar observations; it is never read from simulation truth. The angular components are constrained by geometry, so this augmented six-component representation has four independent Cartesian kinematic degrees of freedom under the fixed-height assumption. This is not an unmodified-paper result or a claim of six independent physical degrees of freedom.

An IMM provides motion tracking and instantaneous curvature probabilities. A separate causal entry-heading estimator provides straight/left/right **maneuver intent** probabilities by integrating angular uncertainty over a straight cone and its left/right complements, weighting by the declared initial class preference, and normalizing. These direction scores are decision confidences, not calibrated IMM posteriors. Velocity is smoothed causally with a 0.2-second time constant; its covariance is conservatively averaged rather than divided by a presumed independent sample count. These are recorded separately and are not multiplied as if independent. Entry direction is learned from noisy state estimates, not from trajectory labels or road geometry. Direction is signed in a proper global orientation, independent of which side contains the serving gNB.

Four observations retain the common-prior block update. Position/velocity remain global through cell changes; angular state and covariance are reprojected to the new sensor pose. Initial velocity remains radial-only with declared uncertainty. No truth heading or future intent is supplied.

All extension settings are explicit in `cfg.six`. Default angular straight tolerance is 12 degrees; initial direction warmup is 0.8 seconds. A stable completed maneuver is held for 1.2 seconds before learning the next entry direction, or 0.5 seconds following a committed handover. This context prevents interpreting every straight segment after a turn as a new intersection intent. This finite context is part of the extension.

## Fixed split and gates, set before validation

Development noise seeds start at 20001. Final validation noise seeds start at 30001 and use different speed/radius/range geometries. Final validation covers eight rotations, both sides of the serving gNB, and nominal/doubled measurement standard deviations. The same physical left/right labels are retained when only the sensor-side layout changes.

Required gates: every final class recall >=95%; >=90% of turning trials have 16 consecutive correct eligible classifications by turn completion; false sustained turns before the maneuver <=5%; rotation/translation equivariance checks and physical reflection label-swap checks pass to numerical tolerance; truth/future isolation and block algebra regressions pass. Straight controls share only the scoring onset of the corresponding turning trial. Inference is never given that onset.

Full-route experiments must be gated on a validation artifact with matching implementation/configuration hashes. If a gate fails, full-route execution must stop. Changes following validation failure require a new held-out seed range recorded in the validation artifact.

After passing, synthetic and OSM experiments run six routes, 20 independent scene seeds per route, and thresholds [0,2,4,8,16,32]. A3 (1/3 dB), DIST and the six-state extension are paired on the same scene realizations. The printed restricted-domain reference remains a recognition control; it is not silently substituted by the extension.

Recognition eligibility is based on acquisition and maneuver context. The separate receding flag is saved; the full-route handover policy still requires receding motion, as in the existing paper-style policy. Recognition by turn completion and permission to issue a handover are distinct metrics.
