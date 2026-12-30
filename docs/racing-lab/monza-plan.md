# ApexIQ Racing Lab | Monza implementation plan

**Owner** Parth Gadekar · **Status** [M0 complete](m0-results.md) · [M1 complete](m1/README.md) · [M2 simulation verified](m2/README.md) · [M3 complete](m3/README.md) · [M4 evaluated](m4/README.md) · [M5 replay verified](m5/README.md) · [M6 evaluated, reliability gate failed](m6/README.md) · [M7 passed in simulation](m7/README.md) · [M8 estimated grip verified](m8/README.md) · [M9 transfer evaluated](m9/README.md) · [M10 continuous replay evaluated](m10/README.md) · [M11 calibrated in simulation](m11/README.md) · [M12 Lesmo transfer evaluated](m12/README.md) · [M13 full-lap strategies evaluated](m13/README.md) · [M14 pit lane and 53 laps evaluated](m14/README.md) · **V1 reference** `a51193e`

**Decision to test.** Can a learned controller negotiate Monza’s first chicane faster than a conventional controller **without increasing invalid runs** under the same simulated vehicle limits? Extend to the full lap only after the chicane test works.

The first deliverable is a synchronized comparison of measured speed and braking through Turns 1–2, followed by a separate 3D race between two simulated cars. A negative result is publishable as an experiment. No real driver ranking, claimed real-world optimum or prediction of championship outcomes follows from this test.

## 1. Evidence already checked

| Input | Finding | Consequence |
|---|---|---|
| [V1 race coverage](../../reports/analysis/coverage.csv), run `20261222T041430Z-73902bcf` | Monza, session 9912, round 16. 20 entries, 19 starts, 976 lap records, two missing durations and one unmatched stint assignment. All 19 pit transitions matched. | Start from the existing calendar, driver and lap keys. Count eligible laps after filtering. |
| Local stints, results and weather | Cars 1, 4 and 81 each completed 53 laps. Fresh mediums through laps 37, 46 and 45 respectively. All recorded rainfall values zero. | Screen laps 5–30 first. Later stints differ in compound and age. Check interruptions and traffic separately. |
| Read-only OpenF1 availability probes | Driver 1 returned 29,611 [car samples](https://api.openf1.org/v1/car_data?session_key=9912&driver_number=1) and 30,700 [location samples](https://api.openf1.org/v1/location?session_key=9912&driver_number=1). Both HTTP 200. | These are whole-session response counts including pre-race samples. They establish availability only. Acquire and checksum fresh copies for the experiment. |
| User notebook and weights | NumPy DQN, 7 → 48 → 48 → 3. Six finite weight arrays of matching shapes. Five ranges, center offset and heading error feed a fixed-speed steering policy. | Preserve the model as a benchmark. Performance and transfer were untested at planning time. |
| Laptop | About 16 GB RAM, 22 logical processors, RTX 3050 Laptop 6 GB listed by Windows. NVIDIA command-line query denied. | Start CPU-first. Benchmark actual throughput before budgeting training. CUDA is optional. |

**Critical measurement limit.** [OpenF1 location](https://openf1.org/docs/#location) is approximate and does not resolve precise lateral placement. At 300 km/h and roughly 3.7 samples/s, a car moves about 22.5 m per sample. [Car data](https://openf1.org/docs/#car-data) reports brake application rather than hydraulic pressure. Neither smoothing nor combining drivers recovers the true apex, steering angle or brake force. Learn speed profiles and braking regions from real observations. Learn lateral paths in simulation.

## 2. V1 isolation and change control

Initial setup from the V1 root, recorded for provenance. For an existing Lab branch use the [Lab README](../../racing_lab/README.md).

```powershell
git worktree add -b codex/racing-lab-monza ../ApexIQ-Monza a51193e
Set-Location ../ApexIQ-Monza
New-Item -ItemType Directory -Force racing_lab
py -3.13 -m venv racing_lab/.venv
```

The worktree starts from the verified release. Keep this plan available in the original workspace. Use a compatible separately pinned Python version if the learning stack requires one. Do not reuse or upgrade the V1 environment.

- All new runtime code, tests, dependency locks, caches and generated assets belong under `racing_lab/`. Keep raw data, weights, local configuration and training logs ignored. The notebook and NPZ remain unchanged in Downloads. Fingerprint local originals and accept their paths through configuration.
- Read the existing Monza files through a read-only input path. Worktrees do not copy ignored raw data. Verify the source run and SHA-256 values from the [manifest](../../reports/analysis/manifest.jsonl). If missing, fetch a Lab-only snapshot and record its own run ID. Never invoke V1 refresh, migrations or BI generation from the Lab.
- Use Parquet and small JSON manifests initially. No writes to V1 PostgreSQL, no report page additions, no modifications to T01–T06, V1 dependencies, Excel or published evidence. Use a dedicated optional database only if the Lab outgrows files.
- Require an empty `git diff --name-only a51193e HEAD -- . ':(exclude)racing_lab/**' ':(exclude)docs/racing-lab/**'` on the Lab branch. Also inspect unstaged, staged and untracked files. Compare original V1 report and workbook hashes before and after a Lab run.
- Keep promotion separate. No merge, hosted service, paid data access, publication or upload of source files in this plan. Review rights before redistributing any data, track geometry or model.

## 3. Architecture and data contracts

```mermaid
flowchart LR
    A[Read-only V1 Monza context] --> C[Lap screening]
    B[Historical OpenF1 feeds] --> C
    C --> D[Measured speed and braking bands]
    E[Independent circuit boundaries] --> F[Headless vehicle simulator]
    D --> F
    G[Original DQN and synthetic track] --> H[Steering transfer test]
    H --> F
    F --> I[Conventional and learned policies]
    I --> J[Paired evaluation]
    J --> K[3D replay and telemetry charts]
    D --> K
```

| Proposed folder under racing_lab | Contract |
|---|---|
| ingest, quality | Immutable endpoint responses. Manifest per attempt with UTC, parameters, HTTP status, checksum, validation and failure. Bound retries, honor Retry-After and share the [historical quota](https://openf1.org/) across processes. |
| telemetry | Separate car and location tables keyed by session, driver and UTC time. Retain source units, missingness and sample age. Lap table keyed by session, driver and lap. Keep all rejection reasons. |
| tracks | Versioned centerline, left and right bounds, driving direction, finish gate, chicane gates, coordinate transform, provenance, units and geometry error. |
| sim, policies | SI units. Each state step records simulation time, position, yaw, speed, progress, controls, lateral acceleration, clearance and validity. Keep original DQN units isolated in its adapter. |
| experiments | Run ID, split membership, source and geometry hashes, code revision, environment lock, seed, physics configuration, reward version, checkpoint, costs and metrics. |
| viewer | Static React, TypeScript and Three.js client. Load recorded trajectories and measured traces through a versioned JSON export. No training in the render loop. |
| tests | Synthetic fixtures for offline checks, optional local integration checks for real files, fixed-seed physics and replay regression cases. |

Every exported series carries one label from **measured**, **derived**, **assumed** or **simulated**. Never store an AI trajectory as an observed driver lap.

## 4. Ordered implementation backlog

Effort ranges are planning estimates for one developer, excluding unattended compute and any geometry licensing delay. Acceptance thresholds below are proposed engineering targets. Freeze them before the final evaluation.

### M0 · Preserve and reproduce the existing agent · 4–6 hours

1. Review notebook cells manually. Port only track generation, reset, observations, movement, network inference and evaluation into testable modules. Avoid running training or download cells automatically.
2. Verify NPZ keys arr_0 through arr_5 with pickle disabled. Check order, shapes, numeric types, finite values and feature normalization. Compare Q-values and greedy actions against the reviewed notebook implementation on fixed states.
3. Evaluate frozen weights, random steering and a simple heading controller on original seed 21 from the four notebook starts. Repeat on five unseen track seeds. Record completion, progress, crashes and steps. Distinguish timeouts from crashes.

**Exit:** identical greedy actions, Q-values within 1e−5 absolute tolerance and repeatable logs. If transfer fails, retain that result. Never compare this fixed-speed model's elapsed time with an F1 lap.

### M1 · Real telemetry and clean comparisons · 8–12 hours

1. Start with car 1, then 4 and 81. Acquire car_data and location per driver. Add intervals for traffic screening. Use V1 laps, stints, pit, weather and control messages. Use FastF1 only as an optional [timing cross-check](https://docs.fastf1.dev/). Record discrepancies rather than blending feeds.
2. Normalize timestamps to UTC. Assign samples to half-open lap windows. Reject overlapping windows or unresolved boundaries. Inspect sample gaps, duplicates, invalid coordinates and clock offsets. Preserve original timestamps. Never forward-fill controls across long gaps.
3. Exclude lap one, pit in/out, missing timing, ambiguous stints, deleted laps, cautions, wet periods and unconfirmed conditions. Flag DRS and traffic. Initially exclude laps with a gap ahead below 2 s near the braking zone and keep unknown traffic separate. Repeat at 1 s and 3 s to test sensitivity.
4. Estimate longitudinal distance by integrating speed over time with lap and sector anchors. Inspect residuals before correction. Compare raw traces on a common distance axis. Interpolate continuous values only across short gaps. Use discrete observations for gear and brake transitions. Display brake onset as the interval between samples.
5. Produce an eligibility waterfall, driver-by-lap matrix and distance plots of speed, braking, throttle, gear and elapsed time. Report median and interquartile bands. Explain effects of different cars, fuel, tyre age, setup and tow.

**Exit:** target at least five comparable traversals per driver, two drivers minimum, no unmarked gaps above 1 s in the studied segment. If support is weak, expand to other 2025 Monza starters with matched conditions or report insufficient evidence. Do not relax quality rules to force a result.

### M2 · Track geometry and vehicle model · 12–20 hours

1. Obtain independently usable Monza geometry with track edges. Verify licensing, scale, direction, continuity, width, chicane layout and start/finish alignment. Compare length and landmarks with the [official circuit guide](https://www.formula1.com/en/racing/2025/italy). Record uncertainty. If boundaries cannot be verified, use a clearly labeled Monza-inspired test track and block real-circuit line claims.
2. Build Turns 1–2 first. Place a flying entry gate before braking and an exit gate down the following straight. Include both chicane apex gates in order. Give all policies the same entry speed, pose, vehicle and conditions. Prevent shortcuts, reversing through gates and exploiting the finish line.
3. Implement a bicycle model with finite steering rate, combined braking/cornering grip, drag and speed-dependent acceleration limits. Start with a fixed 0.01 s physics step and 0.05 s control interval. Check the entire vehicle footprint against boundaries. Treat kerbs conservatively and publish the simulated rule.
4. Estimate attainable speed and deceleration envelopes from training laps. Treat mass, aero, grip and actuator limits as explicit assumptions where unidentifiable. Test braking distance, constant-radius cornering and timestep convergence. Avoid fitting a unique car setup from sparse data.

**Exit:** no teleportation or gate skipping. Halving the timestep changes reference segment time by less than 0.5%. Compare held-out speed traces and sector times with uncertainty. If fit is poor, limit conclusions to simulator behavior.

### M3 · Conventional baseline and learning · 14–24 hours

1. Build centerline following with a speed planner, then a minimum-curvature path with forward acceleration and backward braking passes. Track each path with the same steering and longitudinal controller.
2. Reuse the DQN on the new geometry only as a steering diagnostic with a fixed speed schedule and matched sensor semantics. Its seven inputs omit speed and grip. Keep the network frozen.
3. Build a Gymnasium environment. Start with PPO controlling continuous steering and signed acceleration. Observe speed, heading error, lateral displacement, edge clearances, previous actions and upcoming curvature. Normalize using training data only. No future measured actions or test lap times in the state.
4. Use the historical speed band as an optional reference. Train one policy with it and one without it. Avoid behavioral cloning of unobserved steering or brake force. Add SAC only if PPO learning plateaus after baseline debugging.
5. Reward forward progress and penalize elapsed time, invalid runs and excessive control oscillation. Finish only after all gates. Cap episode duration. Evaluate by actual simulated elapsed time and validity independently of reward.
6. Run a 10,000-step smoke test. Measure steps/s and memory. Start with three seeds at 250,000 steps each, saving checkpoints every 25,000 steps. Estimate hours from measured throughput before scaling. Run headless on CPU first, with rendering disabled.

**Exit:** the baseline completes the segment reliably. At least one learned checkpoint completes a legal traversal. Log every seed, including failures. If no agent completes, investigate reward exploits, observations and controls before enlarging the network.

### M4 · Paired evaluation · 6–10 hours

- Before fitting, reserve a driver and contiguous lap blocks for evaluation. For the initial three cars, use 1 and 4 for development and reserve 81 as a transfer check where eligible. Never split individual samples randomly. Separate calibration validation from simulated policy testing.
- Lock policies before testing. Evaluate identical scenarios across controllers with varied grip, starting speed and entry position. Use at least 100 paired runs per final policy, reporting seed-level performance and independent scenario count. Deterministic duplicates add no evidence.
- Primary comparisons are valid completion rate and paired time difference versus the stronger conventional baseline. Positive delta = baseline time minus learned time. Report matched valid pairs, unmatched failures, median, spread, exit speeds, clearance and a failure-penalized result. Repeat across at least five training seeds before a superiority claim.
- Proposed promotion rule: at least 95% valid, no lower completion rate than baseline, positive lower bound of a 95% paired bootstrap interval clustered by scenario, and consistent benefit across seeds and plausible physics settings. Show seed uncertainty separately. Failure to win is a valid finding. Report simulation uncertainty independently of telemetry errors.

**Exit:** a reviewer can reproduce the comparison and identify where the AI loses. Extend to the full lap only after geometry, validity and evaluation checks pass. Recompute the path globally rather than concatenating corner winners.

### M5 · 3D replay and handoff · 10–16 hours

Build an original open-wheel vehicle and procedural road mesh from the simulation boundaries. Use Blender optionally for a glTF asset. Start with a top-down view, then chase and trackside cameras. Use recorded pose interpolation and wheel motion. Add a time scrubber, speed chart, brake markers, ghost toggle, boundary warnings and synchronized time/distance modes. Distinguish measured speed overlays from simulated paths. Use dashed and solid lines as well as color.

Target 30 FPS at 1080p on the laptop. Verify 0.5×, 1× and 2× playback, pause and seek. Rendered checkpoints must agree with simulation logs within one physics step. If performance falls short, reduce shadows and mesh detail before changing physics.

**Exit:** an offline demo loads a versioned run, explains one valid and one failed attempt, and shows whether the learned policy beats the baseline. Deliver a model card, data dictionary, limitations, replay, test log and decision memo. Recheck V1 hashes and tests.

## 5. First demo and next decision

**Estimated scope:** 54–88 developer hours for the first defensible chicane experiment and viewer. Full-lap tuning, additional circuits, live streaming, multi-car interaction, pit optimization and tyre wear are separate estimates. No paid service is needed for this pilot.

1. Show the original agent on its generated circuit and explain what the saved weights control.
2. Display matched Monza braking traces and their measurement intervals.
3. Race the conventional and learned policies through the same chicane, then pause at the exit to inspect speed and clearance.
4. Change grip and show whether the result holds. End with the measured limitations and the decision to extend, recalibrate or stop.

**First implementation ticket:** M0 plus a one-driver M1 probe. Produce a deterministic DQN evaluation and a driver 1 lap-quality report before investing in 3D assets or large training runs.
