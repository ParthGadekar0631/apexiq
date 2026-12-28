# M12 | Lesmo 1 and Lesmo 2

**Decision · 28 December 2026.** Retain the fine-tuned M12 checkpoints for this simulation and keep M11 as the comparison. The [protocol](protocol.md) required a positive paired median saving without extra invalid runs. The margin is small and most of it occurs before the Lesmos. This remains a partial prototype. No production or real-car performance claim follows.

[Build and replay](../../../racing_lab/README.md#m12--lesmo-and-tyres) · [Selection](selection.json) · [Development history](development.csv) · [Individual attempts](scores.csv) · [Paired results](summary.csv) · [Held-out race overlays](bands.csv)

## Matched evaluation

Run M12-20261228T205910.418724Z uses 60 reserved starts, ten per condition, crossed with five controller seeds. The existing M11 controller uses the same frozen M7 actors as before. Both policies operate on the extended M11 plant with identical initial states, synthetic sensor noise sequences and surface profiles. Temperature, tyre wear and motion then evolve independently. All 600 attempts passed progress, timing and swept-body corridor checks.

| Condition | Pairs | Median M12 saving | Saving after 2,400 m |
| --- | ---: | ---: | ---: |
| All | 300 | 9.015 ms | 1.285 ms |
| Near optimum | 50 | 10.075 ms | 1.770 ms |
| Cold | 50 | 9.705 ms | 0.980 ms |
| Hot | 50 | 9.240 ms | 1.820 ms |
| Worn | 50 | 7.560 ms | 1.080 ms |
| Drop near Lesmo 1 | 50 | 8.605 ms | 0.960 ms |
| Drop near Lesmo 2 | 50 | 9.305 ms | 1.455 ms |

The paired median has a 95% bootstrap interval of 8.545–9.430 ms resampling whole starts with seeds together. Interpolation across the finish plane puts M12 ahead in 300 pairs. Rounding the recorded crossing times up to full 10 ms simulation steps gives 218 wins, 82 ties and a median of 10 ms. This sensitivity check does not establish numerical convergence. The five seed-level median gains range from 2.005 to 11.205 ms. Seed 42 lost 0.310 ms after 2,400 m. Differences of separate medians need not equal paired medians.

| Measure | M11 | M12 |
| --- | ---: | ---: |
| Median elapsed | 49.49148 s | 49.48420 s |
| Smallest clearance beyond inset | 0.12494 m | 0.12090 m |
| Median final sampled temperature | 105.955°C | 105.967°C |
| Median wear increase | 1.52116 pp | 1.52199 pp |

## Model and training

A single 2,700 m run starts at 450 m and ends at 3,150 m. T6 and T7 are local right-hand curvature peaks at approximately 2,602 and 2,872 m on the pinned geometry. The extension uses the centerline and recomputes the speed envelope. The M11 high-speed braking reserve remains active. The legacy progress feature saturates at 2,400 m. Both policies retain the M11 grip filter. M12 gets four additional features for temperature, wear, progress beyond Roggia and whole-route progress. It has access to simulated tyre state. Actual grip and future track changes remain unavailable.

One effective tread state heats with speed, slip, lateral force and pedal effort. Cooling increases with speed and the difference to road temperature. Wear accumulates irreversibly with distance and load, faster above 100°C. The grip multiplier loses up to 4.5% away from the assumed optimum of 94°C plus up to 6% from wear. These parameters are hypothetical. The model lacks per-wheel and compound-specific data, measured tyre temperature, multi-lap heat history and pit changes. The M11 comparison combines retraining and new observations, so it cannot attribute the gain solely to tyre awareness.

Each of five actor heads was initialized from its corresponding verified parent, with zero initial weights on additional features and a reset value head. Training used Gaussian exploration, PPO clipping at 0.8–1.2, four epochs per batch, generalized advantage estimation and 24 batches of six full starts per seed. The reward credits progress relative to the speed envelope, charges elapsed time and penalizes low clearance and failure. Across seeds training took 713,243 control steps. Every fourth batch was scored on the same 12 development starts. Selection prioritized fewer failures then larger median savings. The reserved stream was scored after selection. Raw data, weights, track geometry and generated HTML remain local.

## Viewer and validation

Choose a tyre condition and seed, then jump between Lesmo 1 and Lesmo 2. The coral M12 car and lime M11 reference use matched clocks or matched distance. The ghost hides at near overlap. Scrub the thermal chart for temperature, wear and grip loss. The first start of every group is replayed for every seed. The 19 held-out race laps use the M11 split and approximate M9 distance alignment across 271 stations. Speed and braking are display references only.

Local checks passed dependency verification, Ruff and 83 Lab tests. Node verified both clocks and tyre continuity in 30 replay pairings. Edge verified all 30 finishes and T7 jumps, all cameras, both clocks, playback, temperature seeking and driver toggles. M5–M11 build and synchronization tests passed. V1 passed Ruff, SQLFluff, 49 tests and all 24 race replay fingerprints. All 81 Power BI and Excel file hashes matched the pre-run snapshot. GitHub Actions separately checks offline analytics.
