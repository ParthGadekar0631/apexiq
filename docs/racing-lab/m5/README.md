# M5 | Monza-inspired chicane replay

**Offline replay verified.** Racing Lab remains an independent simulation prototype for Parth Gadekar. ApexIQ V1 stays separate.

## Open the local demo

Open `racing_lab/viewer/dist/index.html` in a WebGL 2 browser. It embeds the client, road and samples. Keep the file and replay.json local. A fresh checkout contains source only.

1. Start paused at T1. Select Chase to see the open-wheel cars. Green is optimized. The dashed coral line and ghost show PPO. Ghost hides the second car and line while retaining its metrics.
2. Restart and play the 450–1200 m segment. Pause, drag the slider or click the speed chart. Jump to braking, T1, T2, minimum PPO clearance or finish. The brake jump uses the first optimized pedal below −5%. The two onset markers can overlap.
3. Time shares a clock and holds each finisher at the gate. Distance shares the optimized car's station. In case 35 at 250k, select Distance and T2 to see 9.101 vs 9.228 s. PPO finishes 131 ms behind. At 25k it loses 10 ms.
4. Select VER, NOR or PIA for a blue median speed and interquartile band from the 2025 Italian GP Race, session 9912. The readout uses the nearest 10 m bin at the primary car's station. The blue strip marks median brake ≥50%. See [M1 exclusions](../m1/README.md).
5. Case 97 has the lowest grip, 25 is closest to nominal and 35 has the highest. Entry speed and offset also change. This comparison cannot isolate grip.
6. Choose M3 DQN failure and jump to Failure. The synthetic steering agent with conventional longitudinal control violates the buffered boundary on its next sweep at 524.74 m. Playback stops at the last pre-step pose. All M4 PPO runs finished.

## Rebuild from the archived experiment

Use the [Lab environment](../../../racing_lab/README.md), pinned M2 geometry cache, original M3 and M4 checkpoints and Node 22.13.1. The exporter verifies the [archived lock](../m4/lock.json) including run names. New training needs separate versioned evidence. Omit --weights to skip the private DQN diagnostic.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M4_RUN = "racing_lab/runs/M4-20261226T223653.185891Z"
$env:M0_WEIGHTS = "$HOME/Downloads/racer_weights.npz"
& $py -m racing_lab.m5_export $env:M4_RUN --weights $env:M0_WEIGHTS
& $py -m pytest -q racing_lab/tests/test_m5_export.py
Push-Location racing_lab/viewer
npm ci
npm run build
npm test
Pop-Location
```

## Model card and decision

**Retain the optimized planner.** The replay uses no-reference residual PPO seed 84 because it includes the narrowest clearance in [M4](../m4/README.md). The examples deliberately stress clearance. Across the full [paired scores](../m4/scores.csv), none of 1,200 final PPO replays beat the matched baseline.

The planner minimizes a curvature proxy and plans speed under [M2 vehicle assumptions](../m2/README.md). [M3 PPO](../m3/README.md) adds bounded steering and pedal corrections with a fixed feature basis and trained actor and critic. Training used a nominal start with progress, time, control-change and terminal rewards. Playback uses deterministic 25,000 and 250,000 step checkpoints. M4 interventions implicate pedal corrections more than steering. The actor rate also affected outcomes. Parth should evaluate revised rewards and early stopping on a fresh development split before promotion, tracking paired time loss, invalid rates and clearance.

Road source © TUMFTM and OpenStreetMap contributors. See [M2 licensing](../m2/README.md). Estimated edges, planar physics and approximate telemetry distance cannot establish real track limits or driver lines. Trees, paint, barriers, wheel motion and cameras are illustrative. Cars cannot collide.

## Replay v1 data dictionary

| Fields | Meaning |
|---|---|
| version, run, geometry, bandsHash | Schema 1, M4 ID with UTC timestamp and SHA-256 of geometry source and M1 bands |
| road | Derived station, left x/y and right x/y in local metres. Positive y points left on approach |
| gates | Derived entry, T1, T2 and exit station in metres |
| runs[].case, grip_scale, speed_delta_mps, lateral_m | ID and assumed grip multiplier, speed perturbation in m/s and leftward start offset in m |
| base, early, late | Simulated optimized, 25k and 250k attempts with gate times in seconds and frames |
| frames | Simulated seconds, station m, rear axle x/y m, yaw rad, speed m/s, actual steering rad, signed pedal and upcoming swept clearance m. Positive pedal drives. Last row holds last command and clearance |
| failure | Optional M3 diagnostic with entry gate only. Zero clearance on rejected sweep |
| derived[driver].speed, brake | Derived from 11 matched measured laps per driver. Rows give distance m, Q1, median, Q3 in km/h or percent |

Continuous poses interpolate between 10 ms samples with fractional finish. Controls and clearance hold the interval value. The 0.25 m warning above the M2 safety margin does not disqualify a valid run.

## Test log · 2026-12-27 UTC

- Export SHA-256 with DQN f1b5a106e8b1fed56dd75ab1a63ccba8c3a6ce9d031a451b52c3100648bf3437. All nine valid traces matched archived gate times, exit speed and minimum clearance within CSV rounding. Six pairs passed pose, clock, endpoint and gate checks within 10 ms.
- Edge via Playwright on loopback loaded no external resources. Verified camera switches, pause, restart, gate seeks, ghost, overlays, checkpoint and case changes, distance sync, low clearance and boundary failure. The page fit at 390 px width.
- At a forced 1920 × 1080 WebGL buffer, counted distinct slider positions on animation frames over 2.25 s per camera. Overhead 57.8 updates/s at 0.500×, chase 58.0 at 0.993× and trackside 59.3 at 1.991×. These measure playback cadence. GPU presentation and sustained performance remain unmeasured.
- Offline npm reinstall, TypeScript build, Node tests, pip check, Lab Ruff and 41 Python tests passed with local inputs. V1 Ruff, SQLFluff and 49 tests passed. Rollback replay matched all 24 sessions. All 81 report and workbook hashes stayed unchanged. GitHub Actions checks V1 separately.
