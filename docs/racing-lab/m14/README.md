# M14 | Monza over 53 laps

**30 December 2026 · Parth Gadekar · Partial prototype**

The fastest of seven tested schedules starts on medium and switches to hard on lap 24. It won on all five frozen M12 policies. The runner-up was within 0.626 to 0.683 seconds over the entire race. This margin is too small to justify a real-world recommendation given the assumptions below.

[Run locally](../../../racing_lab/README.md#m14--53-lap-monza) · [35 races](results.csv) · [40 visits](visits.csv) · [371 viewer laps](laps.csv)

## Comparison

Each schedule uses the same rolling start, 105 kg of fuel, 35°C track, 94°C starting tread and no refuelling. A number marks the lap when the car dives into the pits before the local timing plane. Pairs are matched by controller seed. Gaps are measured against M24 H within each seed before taking the median.

| Schedule | Seed 42 total seconds | Median gap in seconds |
|---|---:|---:|
| M24 H | 5167.433 | 0 |
| H32 M | 5168.116 | +0.671 |
| M35 H | 5169.192 | +1.754 |
| M37 H | 5170.370 | +2.930 |
| H40 S | 5170.374 | +2.921 |
| M45 S | 5172.819 | +5.386 |
| S13 M32 H | 5179.643 | +12.255 |

The M35 H versus M37 H pair isolates a two-lap shift. For seed 42, moving the stop earlier saved 1.178 seconds in simulation. The viewer uses seed 42. Select a ranked schedule to jump to its first approach, then use Entry, Box or Exit for each stop. Race clock aligns elapsed time across laps. Lap clock aligns the start of each chosen lap. Both modes retain cumulative gaps including the pit visit.

## Decision log

- Keep the M13 closed map, M11 on-track dynamics at 100 Hz and M12 residual PPO actions at 20 Hz. Reuse M12-20261228T205910.418724Z and seeds 21, 42, 63, 84 and 105. All strategies are fixed before the start. PPO handles on-track driving. A separate guided path handles the lane. No learned pit strategist, traffic, grid launch, safety car, weather changes or pit crew animation is assumed.
- Use a right-side branch after Parabolica, guided by the [2025 FIA circuit map](https://www.fia.com/system/files/decision-document/2025_monza_event_-_circuit_map_-_monza_2025.pdf). Coordinates and widths are approximations on the pinned M2 centreline. The car brakes before station 5440 m and follows a smooth 17 m lateral offset. Model a further 5 m pull-in to the stall at 5850 m. Apply an 80 km/h cap from 5650 to 6070 m and merge at 6230 m before the local timing plane. The path uses half-metre samples, curvature limits, a backward braking pass and forward acceleration limits. Service consumes idle fuel. Reinitialise the grip estimate after service and resume on-track control at merge. No M13 flat time penalty is added.
- Keep lane geometry, limiter and service constant for every visit. The simulated median limiter-to-limiter time including service is 23.993 s. OpenF1 Monza Race session 9912 in local run 20261222T041430Z-73902bcf has 19 positive lane durations with median 24.916 s and 19 positive stationary times with median 2.9 s. The latter sets the service hold. The 0.923 s lane discrepancy remains a calibration limitation. Lane time differs from net race loss because the competing car must travel the main straight. Observed stint sequences for drivers 1 and 81 inspired M37 H and M45 S. All simulated replacements start fresh at 82°C. The comparison does not replicate their races.
- Use synthetic compound multipliers on M13 grip and wear. Soft uses 1.016 and 1.23 at a 92°C target, medium uses 1.000 and 0.62 at 94°C, hard uses 0.988 and 0.46 at 98°C. No observed pace regression or V1 compound inference is made. Require at least two dry compounds per plan and reject duplicate or final-lap changes. Validate tyre life, pit geometry and traffic effects before applying these results beyond the model.

## Evidence

The OpenF1 snapshot remains local. SHA-256 values for session 9912 are `3ce2d68abcd3c6eae0fa99323de8ec2ce22a8b04d49473649caed455088bae90` for pit.json and `9e08ee692a82aed8d2490451ee867dbaf3c7b5204aa610a930b77ef30905690c` for stints.json.

The final export at 2c1dd27 aligns the position, fuel and tyre samples at each interpolated crossing. All 1855 laps completed with positive fuel and wear below saturation. Local checks covered ordered timing gates, replay continuity, limiter compliance, stationary time, compound changes and the lap ledger. Edge verification covered both clocks, pit navigation, the front camera during service and the two-stop selector. All 90 Lab Python tests and M5 through M14 replay suites passed. V1 checks passed for Ruff, SQLFluff, 49 tests and all 24 replay fingerprints. Hashes matched for 81 Power BI and Excel files. No V1 changes were merged.
