# M7 | Grip-aware Monza chicane

**Decision · M7 passes the simulated reliability and speed targets.** Use it as the learned comparator when episode grip is known. Keep optimized as the conventional benchmark. This independent prototype for Parth Gadekar covers one simulated chicane. Its advantage with noisy or changing grip is unknown.

## Evaluation

[Protocol](protocol.md) frozen at e42d28a · [Checkpoint selection](selection.json) at 5410b42 · [Development checks](development.csv) · [2,754 replay scores](scores.csv) · [Summary](summary.csv) · [Decision](decision.csv)

Run M7-20261228T063517.093905Z uses five seeds per start. The first two groups are independent of development, M4 and M6. The final group deliberately repeats two earlier problem starts. Times saved are optimized minus candidate. Positive means faster. Clearance is the minimum distance of a swept body to the already inset M2 boundary.

| Starts | M6 failures | M7 failures | M7 median saved | M7 minimum extra clearance |
|---|---:|---:|---:|---:|
| 120 uniform | 15/600 | 0/600 | 171.73 ms | 91.92 mm |
| 40 low grip | 14/200 | 0/200 | 84.30 ms | 203.43 mm |
| 2 known failures | 8/10 | 0/10 | 31.07 ms | 295.26 mm |

M7 beat optimized on every recorded pair. On the 585 uniform pairs where both learned policies finished, M7 saved a median 172.00 ms against optimized compared with M6's 181.76 ms. That retains **94.63%** against the 80% target. In low grip M7 traded more speed for clearance. Among 186 common finishes it saved 88.40 ms compared with M6's 217.02 ms. The uniform retention target does not extend to that stress group.

The table uses pooled medians. The decision also checks the median of seed medians using 10,000 scenario resamples, keeping the five outcomes for each start together. The 95% intervals are 171.63–174.55 ms on uniform and 73.39–103.89 ms on low grip. No intervals are assigned to incomplete groups or regressions. An invalid run has no time. These intervals describe scenario variation conditional on the five policies.

## What contributed

- The unchanged optimized controller and its grip-calibrated version (aware) each run once per start. Summary counts repeat each deterministic baseline across the five matched seeds. Calibration alone made the conventional controller a median 28.18 ms slower on low grip.
- The taper control uses frozen M6 weights with the calibrated planner and scaled residuals, without M7 training or the grip input. It also completed all 810 comparisons. The observed reliability gain cannot be credited solely to learning.
- Relative to taper, M7 saved a paired median 9.55 ms on uniform and 7.91 ms on low grip, winning 465/600 and 194/200 respectively. M7's minimum uniform clearance was smaller than taper's 100.80 mm. Test uncertain grip and out-of-range starts on new data before expanding the claim.

## Model and assumptions

Each M6 selected checkpoint initializes a separate PPO fine-tune. Every episode resets speed by ±3 m/s and lateral position by ±1.4 m. Grip alternates between draws from 0.90–0.93 and 0.90–1.06, constant within an episode. The simulator supplies exact grip to the plant, the pedal planner and the formerly unused policy observation slot 10 as 5 × (grip − 1). Residual means before tanh scale from 0.25 at grip 0.90 to 1 at 0.946875, then stay at 1. Inference folds this constant into the network biases and output weights for the existing M4 driver. Loading a bare checkpoint into M6 would omit these adjustments.

M6's pace reward loses an additional 1.5 × max(0, 1 − margin/0.25)² per decision. Training approximates margin using nearby edge samples and the oriented vehicle rectangle minus the M2 inset. Evaluation uses M2 swept polygons. The 16 development cases determine early stopping. Selected additional steps for seeds 21, 42, 63, 84 and 105 were 15k, 60k, 55k, 55k and 5k. No evaluation start was used for selection.

## View and verify

Open the local file `racing_lab/viewer/dist/m7.html`. Use Distance, select M6, jump to Failure, then select M7 to inspect the same station. Resume to Finish. The green car stays optimized and the dashed ghost changes. Regression 105 uses seed 21 and regression 97 uses seed 84. M6 crossed the margin at 957.98 and 953.86 m respectively. M7 finished 25 and 29 ms ahead of optimized. The other examples are the first uniform and low-grip starts. Schema 3 reuses [M5 fields](../m5/README.md) with early = M6, late = M7, source = group and seed per pair. All trajectories are simulated.

[Rebuild commands](../../../racing_lab/README.md) · On 2026-12-28 UTC, original M2 simulation with direct policy observations reproduced the four M7 examples within score rounding. Edge exercised all eight comparisons. TypeScript and Node checks covered 8 M7, 15 M6 and 6 M5 pairs. Lab pip check, Ruff and 53 tests passed. V1 Ruff, SQLFluff and 49 tests passed. Rollback replay matched 24 sessions. Hashes matched for 81 Excel and Power BI files. GitHub Actions covers V1 separately.
