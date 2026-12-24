# M0 | Frozen steering benchmark

**Status** Complete for the synthetic benchmark. Racing Lab remains a partial prototype.
Parth Gadekar · Independent simulation · V1 baseline `a51193e`

The frozen DQN completed three laps without a crash in all 24 scenarios.
All 20 starts on the five additional tracks succeeded. A controller that followed
only the local tangent also finished every first lap, then crashed on lap two
in every run. Stopping at one lap would have hidden that difference.

| Policy | First lap | Median steps to first lap | Crash-free through 650 | Crashes | Timeouts |
|---|---:|---:|---:|---:|---:|
| Frozen DQN | 24/24 | 184 | 24/24 | 0 | 0 |
| Heading only | 24/24 | 210 | 0/24 | 24 | 0 |
| Random | 0/24 | — | 0/24 | 24 | 0 |

[All simulated episodes](m0-episodes.csv) · [Run manifest](m0-manifest.json) · [Reproduction instructions](../../racing_lab/README.md)

## Decisions and interpretation

- Preserve the notebook's track seed 21 and add consecutive seeds 22–26 before evaluating. Each generated track has starts at 0°, 90°, 180° and 270°. The notebook trains on 21. The checkpoint alone cannot certify its complete training history. Four starts on one track share geometry.
- Freeze the original seven inputs and three actions. Use the first maximum Q-value with zero exploration. The heading control turns toward the local tangent when the absolute error exceeds 3.75°. It has no offset correction. Random steering samples uniformly with a separate deterministic stream per start.
- Count a first lap at the first collision-free step with at least 2π net angular progress. Keep driving until a car corner leaves the track or step 650. Record crashes even after a completed lap. A timeout means reaching the limit without crashing or finishing a lap. Progress is net angular displacement in turns. A blank first-lap step means no valid completion.
- The DQN took 182–185 steps to finish the first lap. Fixed speed makes this a path-length comparison in synthetic units. No braking, tyre model, real circuit geometry, telemetry or lap-time prediction is involved. This supports retaining the DQN as a steering benchmark. It does not establish Monza performance.
- Next milestone is M1, starting with historical 2025 Monza Race telemetry quality for car 1. Keep V1 read-only.

## Verification record

Reviewed the notebook definitions for the track, car, forward pass and greedy evaluation (zero-based cells 4, 6 and 8). Generated [fixed references](../../racing_lab/tests/reference.json) using those definitions and the supplied weights, without running training, animation or download code. Sampled steps 0, 7, 20, 81, 145, 210, 450 and 649 at each original start before steering. All 32 greedy choices matched, with maximum absolute Q error 0 against a 0.00001 limit. All four full seed-21 evaluations matched the reference including reward and progress.

At revision `48c0768`, UTC runs `20261224T063525.607785Z` and `20261224T063529.703765Z` produced identical CSV bytes. Only the first result is counted. The manifest records the SHA-256 of the CSV under its original name episodes.csv. Source files and raw run directories remain local.

Lab Ruff and all 13 local tests passed, including the private checkpoint comparison and replay of all 72 rows. The existing GitHub workflow covers V1 only. V1 Ruff, SQLFluff and 49 tests passed locally. Rebuilding and replaying all 24 sessions in a rolled-back transaction matched saved fingerprints. All 81 checked Power BI and Excel file hashes stayed unchanged.
