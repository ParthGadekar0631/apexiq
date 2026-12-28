# M9 | Curva Grande and Variante della Roggia

**Decision, 28 December 2026.** The frozen M7 PPO controller with the M8 grip estimator passed the [predefined simulation criteria](protocol.md). Keep the original weights and filter for this sector. Treat the result as a partial prototype. It covers an independent flying start at 1,200 m through 2,400 m, with no carryover from the first chicane. The planner uses a new reference line for this geometry.

## What transferred

All 1,320 simulations finished within the model limits. Each of 60 starts has two planner controls and four PPO modes with five seeds each. The reference below is the planner given current grip. Positive times mean PPO finished sooner.

| PPO grip input | Faster pairs | Median saving | Minimum extra clearance |
| --- | ---: | ---: | ---: |
| Current grip | 300/300 | 103.41 ms | 0.323 m |
| M8 clean | 300/300 | 91.12 ms | 0.322 m |
| M8 noisy | 300/300 | 88.255 ms | 0.322 m |
| M8 stressed | 299/300 | 93.565 ms | 0.322 m |

The noisy result has a 95% bootstrap interval of 79.99–97.06 ms across 5,000 resamples of whole starts, keeping seeds together. The median gain was 0.19 ms through Curva Grande and 87.975 ms after the 1,800 m split. Against the fixed nominal planner the gain was 81.27 ms. Compared directly with PPO using current grip, noisy estimation cost 5.335 ms. Paired medians need not add up. The current-grip planner kept 0.751 m beyond the safety buffer, more than twice the noisy controller's minimum.

## Where the estimator struggled

Mean absolute error in percentage points of the grip multiplier across 240 noisy runs with changing surfaces follows.

| Window | M8 noisy | Holding exact entry grip |
| --- | ---: | ---: |
| Curva Grande, 1,200–1,800 m | 4.853 | 1.765 |
| Roggia, 1,950–2,250 m | 1.760 | 8.869 |

Three of the four changing groups start changing only after the bend. Holding exact entry grip has a head start there. M8 starts at 0.98 and receives less evidence before braking. For the group with a drop inside the bend, M8 did beat holding entry grip there (5.99 versus 7.061 points). The [first chicane](../m8/README.md) used different starting states and disturbance locations. Direct sector rankings would be misleading.

The simulator supplies precise pose and actuator feedback. The inherited stress outages at 3.5–9.5 s mostly precede Roggia braking. Test outages centered on braking and a continuous T1–T5 run before making wider reliability claims.

## Inspect the evidence

Open the [local replay after building](../../../racing_lab/README.md#m9--curva-grande-and-roggia). Try case 2 in distance mode at T3, then jump to T4 and T5. Compare noisy M8 against the aware planner for pace and against live PPO for estimation cost. The first five cases cover each surface group with seed 21. All 30 replay traces are checked against recorded scores.

The [display bands](bands.csv) use the same 11 matched laps per driver from M1 (VER, NOR, PIA, 2025 Italian GP race 9912). Integrated distance is scaled to 5,793 m per lap, then sampled every 10 m using interpolated speed and nearest brake state. Quartiles use nearest samples. The original traffic screen applies to the first braking zone only. Alignment and model speed are approximate. Near T4 the first simulated case is around 77 km/h while Verstappen's median at 2,150 m is about 117 km/h. These overlays provide context only. Neither the simulated line nor its time gain is validated for a real car.

Run M9-20261228T075250.271641Z · [Input hashes](lock.json) · [Individual outcomes](scores.csv) · [Grouped comparisons](summary.csv) · [Decision](decision.csv)

Local checks passed with 63 Lab tests, dependency checks and Ruff. Viewer checks covered 45 M9 pairings in Node and Edge, plus M5–M8 build and Node regressions. Edge checks included chase playback, trackside jumps and telemetry toggles. V1 passed Ruff, SQLFluff and 49 tests. All 24 race replay fingerprints matched, and 81 Power BI and Excel file hashes stayed unchanged.
