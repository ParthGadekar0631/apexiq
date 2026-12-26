# M4 | Which controller should drive the chicane?

**Keep the optimized conventional controller.** Both PPO variants met the completion requirement, but neither final variant beat the baseline on a single paired run. M4 evaluation is complete. PPO promotion failed. ApexIQ Racing Lab remains a Monza-inspired simulation prototype for Parth Gadekar.

![Paired time losses and control interventions](paired.svg)

## What changed across starts

The [protocol](protocol.md) and [input lock](lock.json) were committed before evaluation. The 120 independent simulated cases vary grip from 90% to 106% of nominal, entry speed by ±3 m/s and the rear axle position by ±1.4 m across the 450 m gate. Position is measured along the left normal, with heading tangent to the track. These assumed ranges are not measured probabilities.

Each case contains one optimized baseline and 20 learned runs covering two reference settings, five seeds and two checkpoints. All 2,520 runs were valid, so there are no unmatched failures. Baseline median time was 13.973 s. The smallest extra clearance was 0.114 m (case 35, no reference, seed 84 at 250k). Do not extrapolate complete reliability beyond these starts.

| PPO variant | Steps | Median paired loss | 95% scenario interval | Range of seed medians | Mean loss including failures |
|---|---:|---:|---:|---:|---:|
| No reference | 25k | 1.75 ms | 0.90 to 2.06 ms | −17.71 to 13.14 ms | 1.16 ms |
| No reference | 250k | 64.17 ms | 63.70 to 65.40 ms | 17.54 to 199.49 ms | 101.22 ms |
| Speed reference | 25k | 3.85 ms | 3.11 to 4.04 ms | −3.59 to 17.39 ms | 4.43 ms |
| Speed reference | 250k | 133.15 ms | 128.98 to 141.16 ms | 101.17 to 260.53 ms | 159.28 ms |

The chart and report show **loss** (PPO minus baseline). The [summary CSV](summary.csv) and [per-seed scores](seeds.csv) follow the protocol's opposite sign, positive for improvement. Compute a paired median across cases for each seed, then a median across those five values. Resample entire scenarios with replacement 10,000 times (seed 41028), retaining the same indices across seeds. The percentile interval measures scenario uncertainty conditional on these five seeds. Seed variation is wider. The penalty metric averages paired times with failures charged 30 seconds.

Low grip amplified the gap. Pooled final losses in the no-reference arm were 92.63 ms below 0.96 grip versus 55.48 ms at or above 1.02. The reference arm lost 147.57 and 121.08 ms respectively. The [factor slices](slices.csv) use pooled medians with cut points 0.96 and 1.02 for grip, −1 and +1 m/s for speed, −0.5 and +0.5 m for offset. Each cut point belongs to the higher group. These descriptive groups have different sizes and are not causal estimates.

## Why performance deteriorated

Each final checkpoint lost to its early counterpart in all 120 matching cases. [Sector differences](progression.csv) show losses before Turn 1 and between the turn gates in all ten seed/variant medians. The exit sometimes recovers a little time. Here baseline columns refer to the early checkpoint, and phase losses use late minus early.

**Pedal adjustments explain more of the nominal slowdown than steering.** We replayed the same ten pairs at the original M3 start with one residual channel disabled at a time. With steering only the median late-minus-early loss was 17.8 ms (6/10 slower). With pedal only it was 89.9 ms (10/10 slower). With both it was 116.5 ms. The channels interact, so the losses do not add. In [controls.csv](controls.csv), modes 1, 2 and 3 mean steering, pedal and both. The controller underneath remains active throughout.

**Large actor updates contributed to drift.** Median actor weight norm grew from 0.086 to 0.468. We reproduced all ten original final parameter arrays exactly and ran 30 additional 250k-step fits. Each intervention changed one setting while preserving the seed, initial features, noise draws and minibatch ordering. The [nominal refits](refits.csv) stayed separate from the locked evaluation.

| Change from M3 | Faster pairs | Median paired gain | Median final time |
|---|---:|---:|---:|
| Original | — | — | 14.042 s |
| Actor rate 0.00035 → 0.000035 | 8/10 | +58.4 ms | 13.982 s |
| Hold exploration standard deviation at 0.24 | 2/10 | −65.3 ms | 14.133 s |
| Remove command smoothness penalty | 5/10 | +4.8 ms | 14.007 s |

The smaller updates limited actor norm to a median 0.129. They helped, but the nominal conventional benchmark was still faster at 13.924 s. Removing the penalty gave mixed results, while constant exploration generally worsened performance. Neither explains the degradation alone. The fixed training start, feature representation and credit assignment remain possible contributors. The speed reference is an extra observation, not a measured brake force or an instruction to imitate the drivers.

**Next experiment.** Keep the optimized controller for M5. On a fresh development set, test the slower actor with smaller pedal authority and validation-based early stopping. Reserve new scenarios before comparing a revised policy. Do not select a new winner using the M4 test set.

## Audit and scope

[2,520 scores](scores.csv) · [Additional seed logs](extra.csv) · [Reproduction](../../../racing_lab/README.md)

Run M4-20261226T223653.185891Z uses M3 seeds 21, 42, 63 plus 84 and 105. Policy IDs encode reference flag (0 off, 1 on), seed and step. The runner uses compiled 10 ms M2 dynamics, 50 ms controls, spline projection, directional gates and swept polygons with M2's inset. It batches footprint checks and uses a segment index for clearance. Three parity cases were checked against original M2 replay. Controller assumptions stay nominal as actual grip varies. The M1 and M2 reservations remain unchanged. The experiment addresses simulated policy behavior only.

The initial parallel attempt saved no cases. The serial run resumed from 47 saved cases after an interruption. Validation checked all IDs and scenario values before aggregation. 39 Lab tests and 49 V1 tests passed, plus Ruff, SQLFluff and the 24-session rollback replay. All 81 V1 report and workbook hashes matched. The GitHub workflow checks V1 separately.
