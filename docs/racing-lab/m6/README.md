# M6 | Pace improves, low-grip reliability fails

**Decision · Keep the optimized controller as the benchmark.** The revised PPO cleared the speed hurdle on completed pairs but missed the [predefined all-valid requirement](protocol.md). This remains an independent Monza-inspired simulation prototype for Parth Gadekar.

## What changed

The reward measures time saved over the same interval of the nominal optimized trajectory. It penalizes pedal corrections four times as strongly as steering corrections and removes the old finish bonus and command-change cost. The M3 features, actuator limits, optimizer, training start and exploration schedule stayed fixed. Compare the two 25k checkpoints to assess this reward package. No individual term was isolated.

Every 5k steps the trainer checked 12 separate development starts and restored the best saved policy for scoring. Fewer failures took priority over median paired time. Training ended after four checks without sufficient improvement. All five last checkpoints failed one development start each, while all selected checkpoints completed all 12.

| Seed | Selected | Stopped | Selected median vs optimized on development |
|---|---:|---:|---:|
| 21 | 45k | 65k | −181.9 ms |
| 42 | 45k | 65k | −172.0 ms |
| 63 | 35k | 55k | −184.7 ms |
| 84 | 25k | 45k | −172.4 ms |
| 105 | 45k | 65k | −191.4 ms |

[Development history](development.csv) · [Frozen selection and hashes](selection.json) · Run M6-20261227T052628.093923Z. The protocol was committed at 81de60c and selections at 4487040 before evaluation. Total training was 295k of 1.25M possible steps. No M6 model was run to 250k, so a comparison with archived 250k combines the reward and training duration changes.

## Reserved evaluation

The 120 starts crossed with five seeds yield 600 comparisons per policy, with a single optimized replay reused per start. The [2,520 scores](scores.csv) cover four PPO groups plus optimized. Seeds sharing a start are correlated. The table gives pooled medians only for pairs that both finished. Negative differences favor the candidate.

| Candidate | Reference | Completed pairs | Wins | Median difference |
|---|---|---:|---:|---:|
| M6 selected | Optimized | 597 | 597 | −179.58 ms |
| M6 selected | Archived 25k | 597 | 597 | −177.44 ms |
| M6 selected | Archived 250k | 597 | 597 | −266.88 ms |
| M6 selected | M6 fixed 25k | 596 | 476 | −24.10 ms |
| M6 fixed 25k | Archived 25k | 599 | 599 | −165.21 ms |

[Descriptive comparisons](descriptive.csv) use five-decimal score exports. [Complete-pair statistics](summary.csv) use the median of seed medians before rounding. The 95% scenario bootstrap and corresponding estimate are blank whenever a pair is missing. Failed runs have no assigned finish time. A conditional gain cannot qualify a policy for promotion.

All three selected failures occurred in case 105 at grip 0.90224. Seeds 21, 42 and 105 breached the buffered boundary between 955.94 and 957.98 m. The fixed M6 25k failed once (seed 63) on that same start. Both archived groups and optimized completed every start. The minimum additional clearance on successful selected runs fell to 0.00366 m versus 0.36574 m for optimized. The incentive to carry speed may be consuming margin. These paired runs cannot establish grip as the sole cause.

Parth should reserve a fresh test set and evaluate clearance-aware selection and low-grip training before extending the circuit. Track failure counts, minimum clearance and paired time together. Treat these 120 starts as reviewed evidence from now on.

## Replay and verification

Open `racing_lab/viewer/dist/m6.html` locally. The solid green car is the reference. The dashed coral ghost is the selected M6 policy. Compare with Optimized, Old 25k or Old 250k. Both archived options use the same seed as the ghost and no speed reference. The original M5 comparison remains in index.html.

The first three M5 examples use seed 84. Case 35 gains 149 ms against optimized, while case 97 fails at 953.86 m. The two held-out examples use seed 21. Case 1 is the first reserved start and case 105 illustrates the observed failures. The viewer stops before the rejected sweep, omits unreached gates and shows no finish time. These examples illustrate behavior and are separate from policy selection.

The [M5 dictionary and limitations](../m5/README.md) apply. Schema 2 adds the M6 run ID, per-case source, seed, selected step count, checkpoint hash and selected trace with optional failure reason. Road geometry and M1 bands are unchanged. The local m6.json SHA-256 is f49bc5fb6d2254720b59b63e1290d8faf9f44f8781efa98a60bae5218f8287b0.

On 2026-12-27 UTC, original M2 simulation confirmed all five selected examples, including both failure stations. Edge exercised all 15 comparisons. Node tested both clocks, gates and endpoints plus the six M5 pairs. TypeScript, pip check, Lab Ruff and 47 Lab tests passed. V1 Ruff, SQLFluff and 49 tests passed. The 24-session rollback replay matched V1 fingerprints and 81 report/workbook hashes were unchanged. GitHub Actions covers V1 separately.
