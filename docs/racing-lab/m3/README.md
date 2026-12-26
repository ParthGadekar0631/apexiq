# M3 | Monza-inspired chicane

**M3 exit checks passed. Keep the optimized controller as the benchmark.** This is an independent simulation for Parth Gadekar. Racing Lab remains a partial prototype.

All 60 saved PPO checkpoints finished the nominal course under M2's swept-body and gate checks. The racing-line optimizer improved the centerline controller by 0.340 s, with less clearance. None of the six final PPO policies improved on the optimized controller.

| Controller | Simulated time (s) | Smallest additional clearance (m) |
|---|---:|---:|
| Centerline with speed planner | 14.264 | 1.562 |
| Optimized path with the same controller | 13.924 | 0.368 |
| Residual PPO, no speed reference | 13.987 [13.976–14.120] | 0.123 |
| Residual PPO, with speed reference | 14.036 [14.020–14.056] | 0.156 |

For PPO these are final checkpoint medians [range] across training seeds 21, 42 and 63. Clearance is the minimum across seeds, beyond M2's 0.20 m inset. All times use the same nominal flying start and 10 ms physics step. The M2 reference took 15.115 s under a different speed ceiling. The centerline row isolates the effect of changing the path under the M3 planner.

![Checkpoint medians and ranges](history.svg)

The best individual checkpoint used the speed reference at 50,000 steps (seed 42, 13.92084 s). Its 2.89 ms advantage was selected from 60 attempts on one scenario. Median performance worsened during training. A useful next experiment is to compare rewards based on time relative to the planned pace and test early stopping on a separate development set. Keep the six final policies frozen for M4. No claim about real drivers or optimal Monza lines follows.

[All scores and checkpoint hashes](scores.csv) · [Training runs](training.json) · [Nine baseline probes](baseline.csv) · [Commands](../../../racing_lab/README.md)

## Controller decisions

- Use the [M2 corridor and vehicle](../m2/README.md). Optimize normal offsets on a 3 m grid with fixed ends, ±1.55 m bounds and a small offset penalty. Minimize squared changes in unit tangent as a discrete curvature proxy. This is a local numerical solution. The controller and vehicle can deviate from the planned path.
- Compute a curvature speed cap followed by backward braking and forward traction passes. Use the same pure pursuit and signed pedal feedback on both paths. Both start at the training median of 92.754 m/s. The nine conventional baseline probes cover grip multipliers 0.98, 1.00 and 1.02 with entry speed changes of −1, 0 and +1 m/s. All nine passed.
- The frozen M0 DQN uses its five normalized rays, right-positive offset and signed heading error. Translate the original heading change per distance into an equivalent steering angle, leaving the centerline speed schedule fixed. It crossed the boundary at station 524.74 m, before Turn 1. Scale, control timing and dynamics differ from the notebook. This is a transfer diagnostic only.
- PPO adjusts the optimized controller at 20 Hz. It can add up to 0.45 signed pedal and a speed-limited steering correction capped at 0.11 rad. The observation includes geometry preview, normalized speed, heading, offset, lateral margins, station, actuator state, previous commands and planner speed error. Only the reference arm adds the local M2 training median speed error. No held-out speed, future control or lap time is used. Inputs use fixed physical scales.

## Training and verification

- The NumPy PPO-Clip implementation uses separate learned Gaussian mean and value heads over 17 inputs, 32 fixed random tanh features and a bias. A tanh transform bounds sampled actions. Standard deviation decays from 0.24 toward 0.11. Clip ratio 0.2, discount 0.995, GAE 0.95, five epochs of 250-sample minibatches per 1,250 steps, Adam rates 0.00035 for the actor and 0.003 for the critic. The checkpoint contains inference parameters only.
- Reward is 0.02 per metre minus elapsed seconds and a penalty for changes in commanded steering and pedal. Finishing adds 3, an invalid trajectory or 30 s timeout subtracts 10. PPO episodes use the same starting pose. Nine exploratory training failures were logged across the six runs. The scored policies use the deterministic action mean before squashing.
- The 10,000-step seed-21 warm smoke run M3-20261226T222308.804114Z measured about 36,156 steps/s and 149 MiB sampled process RSS. The first cold run included compilation (2,216 steps/s, 200 MiB). Training run M3-20261226T222325.107207Z used CPU only, 250,000 steps per seed per arm, with local snapshots every 25,000 steps. All snapshots stay local alongside the notebook and source geometry.
- The compiled training loop implements 10 ms M2 dynamics with interpolated projection and a swept-box approximation. Its one-step equations matched 200 sampled M2 states. The authoritative M2 replay uses cubic projection, swept polygons and directional gates. A reduced-grip baseline probe exposed a projection lag of about 1.7 mm at Turn 1. When the projection and gate plane disagree near a gate, the simulator now solves for the orthogonal station on the spline. The gate rule is unchanged.
- Scoring run M3-score-20261226T222619.169938Z at f59f5b2 reproduced the pre-fix score CSV byte for byte. The six final checkpoints and optimized baseline also finished at 5 ms. These repeats check numerical behavior and do not add independent scenarios. The full paired M4 experiment is pending.
- Local verification passed 34 Lab tests, 49 V1 tests, Ruff, SQLFluff, dependency checks and the 24-session rollback replay. All 81 checked V1 report and workbook hashes matched their pre-M3 values. GitHub's existing workflow covers V1 only.
