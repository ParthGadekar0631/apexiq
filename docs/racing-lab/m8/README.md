# M8 | Estimating grip through a changing chicane

**Decision · M8 passed the [simulation targets](protocol.md).** Use M8 as the experimental controller when exact simulated grip is unavailable. Retain M7 Live as a reference with privileged information. ApexIQ Racing Lab remains an independent prototype for Parth Gadekar.

## What changed

The five [M7 policies](../m7/README.md) and vehicle dynamics are frozen. Each replay changes the plant's friction multiplier with distance at 100 Hz. The policy and pedal planner receive the same control value every 50 ms. M7 Entry holds the true entry grip. M7 Live gets exact current grip at each control tick. These are two applications of the original policy to a new experiment.

M8 starts at 0.98 with an uncertainty scale of 0.06. The filter processes delayed sensor packets every 10 ms after integration. During braking above 16% it uses the length of the lateral and drag-corrected longitudinal acceleration vector, dividing the longitudinal component by brake fraction before taking the length. Under apparent steering saturation it uses lateral acceleration alone. Both normalize by nominal M2 capacity at sensed speed. This relies on the simulator's friction-circle and drag equations.

The scalar filter adds process variance between updates and increases gain when innovations exceed 0.045. It ignores missing, implausible or uninformative samples. The estimate stays in 0.90–1.06. Control subtracts 0.8 estimated standard deviations with a 0.90 floor. This heuristic uncertainty is not a calibrated confidence interval. The steering and pedal residuals and grip-dependent authority still come from M7.

### Assumed conditions

- Constant grip, a sustained drop over 12 m, a 50 m patch including its 12 m onset followed by 24 m recovery, and drying over 170 m. Each profile has 30 new starts varying speed and lateral offset. The entry and target multipliers, station and noise seed appear in the [lock](lock.json).
- Clean uses exact synthetic packets. Noisy adds independent Gaussian standard deviations of 0.20 m/s in speed, 0.35 m/s² in each acceleration and 0.0015 rad in steering, plus fixed episode biases drawn at 35% of those scales. Delay is 20 ms and random loss probability is 3%.
- Stress triples noise and bias, delays packets by 60 ms, drops 9% at random and adds three possibly overlapping 250 ms outages. Identical standardized disturbances are shared by start. The signed pedal command, localization and ordinary controller state remain exact. Only M8's estimator sensors are perturbed.

## Paired findings

[Run M8-20261228T065711.633757Z](lock.json) · [3,000 scores](scores.csv) · [Summary](summary.csv) · [Decision](decision.csv). Protocol c740570 and evaluation code 9df4562 preceded scoring.

| Mode | Finished | Minimum extra margin on finishes | Median time vs M7 Live |
|---|---:|---:|---:|
| M7 Entry | 588/600 | 0.18 mm | 0.00 ms |
| M7 Live | 600/600 | 91.88 mm | 0.00 ms |
| M8 Clean | 600/600 | 92.40 mm | +9.56 ms |
| M8 Noisy | 600/600 | 92.20 mm | +16.72 ms |
| M8 Stress | 600/600 | 92.33 mm | +32.33 ms |

All 12 entry-hold failures were boundary violations on sustained drops, cases 6, 34 and 70. Noisy M8 took 45.97 ms longer than Entry on their 588 common finishes. It was 85.78 ms faster on drying starts and 138.09 ms slower on completed sustained drops. The paired median gap to Live has a 95% interval of 12.00–21.65 ms from 5,000 whole-start resamples, keeping seeds together. Positive gaps mean slower. Failed runs have no finish time.

On the 450 changing-surface attempts, mean absolute grip error from 800–1000 m fell from 8.631 percentage points for Entry to 2.207 for Noisy. This is the raw estimate, before the conservative control adjustment. Errors average available samples per attempt, then attempts. Failed runs stop at their first rejected sweep. Over the full patch profile, Entry had lower error than Noisy (2.342 vs 5.448 points). On a straight or after grip returns, weak acceleration may leave the estimator without evidence. Test unmodeled sensor drift and uncertain vehicle parameters before extending the claim.

## Replay and verification

Open `racing_lab/viewer/dist/m8.html` locally. Select **Drop Case 70**, **Entry**, **Noisy**, then **Distance** and **Failure**. Switch to **Live** to continue to the finish. The solid green car is M7 and the coral ghost is M8. The surface panel follows the M8 station. Its blue trace is simulated truth, dashed coral is estimated grip, and dotted yellow is the applied value. The shaded band is clipped to the simulated range. OpenF1 speed bands remain independent historical context. No grip readings came from real F1 telemetry.

The viewer includes the first start per profile and the additional failure case, all with seed 21. Schema 4 extends [M5](../m5/README.md) with base = Entry and variants = live, clean, noisy, stress. Grip rows contain truth, prior estimate, applied value, uncertainty scale, packet present and observation accepted for each 10 ms interval. The last two flags describe processing for the next step. M7 uses its applied grip in the estimate column. Live has a small between-tick error because it holds its last command for 50 ms.

On 2026-12-28 UTC, 58 Lab tests passed, including constant-grip parity, future-profile independence, dropout and score reproduction. Edge exercised 30 comparisons and both camera playback and chart seeking. Node verified both clocks and rebuilt M5–M8 viewers. A local loop timed 10,000 warmed estimator calls on one synthetic braking packet at 0.4 µs median and 0.9 µs p99, excluding sensing, compilation, policy and rendering. This is a causal simulation with offline playback. No hardware deadline or live F1 connection was tested.

Lab Ruff and pip check passed. V1 Ruff, SQLFluff, 49 tests and 24-session rollback replay passed. All 81 report and workbook hashes matched. GitHub Actions checks V1 separately. See [rebuild steps](../../../racing_lab/README.md).
