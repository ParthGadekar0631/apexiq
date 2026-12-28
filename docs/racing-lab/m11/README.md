# M11 | Tyre response and braking calibration

**Decision · 28 December 2026.** Keep the calibrated setup with a high-speed braking reserve for this Monza-inspired prototype. It improves the held-out speed and braking comparison, and the model detects grip changes during Curva Grande. The controller still uses the five original M7 policies. Speeds across versions reflect different simulated vehicles.

[Study protocol](protocol.md) · [Calibration grid](fit.csv) · [Final inputs](lock.json) · [All scores](scores.csv) · [Summary](summary.csv) · [Fresh starts](fresh.csv) · [Held-out lap errors](validation.csv) · [Replay instructions](../../../racing_lab/README.md#m11--tyres-and-braking)

## Race comparison

We kept the M2 split of the matched 2025 Italian Grand Prix laps. VER and NOR laps 10, 11, 12, 15, 16, 17 and 19 supply the calibration median. Their laps 21, 25, 27 and 29 plus all 11 PIA laps are held out from fitting. The original M10 analysis has already shown aggregate race data. This comparison is internal to one event.

Each of the first six starts (one per surface group, seed 21, noisy) is compared with each of the 19 evaluation laps for each model. Absolute speed error uses 196 stations at 10 m spacing. The 114 comparisons per model share laps and starts. Mean absolute brake-onset error uses the first simulated pedal below −0.16 or observed brake flag in the approach windows 550–910 and 1,800–2,130 m. Brake pressure in M11 includes lag. The position scale uses the M9 speed integral normalized to 5,793 m. Sampling and alignment limit precision.

| Mean absolute error | M10 | M11 |
| --- | ---: | ---: |
| Speed, all laps | 22.51 km/h | 10.12 km/h |
| Verstappen | 21.62 km/h | 9.89 km/h |
| Norris | 23.50 km/h | 11.28 km/h |
| Piastri | 22.47 km/h | 9.78 km/h |
| First braking point | 35.79 m | 8.42 m |
| Second braking point | 21.23 m | 8.42 m |

The grid ranks 48 configurations on the training median, with a nominal surface and the live-grip seed 21 control. The loss is overall speed MAE plus 0.25 times the sum of approach speed MAEs and 0.08 times the sum of absolute onset offsets. The selected base drag area is 1.30 m², downforce area 2.85 m² and effective braking fraction 0.72 (the lower edge of the grid). These effective values depend on the assumed vehicle, controller and distance alignment. The 300 noisy runs have a median of 34.082 s versus 32.079 s for M10. This slower replay follows race speeds more closely.

## Grip and reliability

| Mean absolute grip error in percentage points | M10 noisy | M11 brake updates only | M11 noisy |
| --- | ---: | ---: | ---: |
| T3, all starts | 1.849 | 1.844 | 0.823 |
| T3, only drops in the bend | 7.248 | 7.376 | 1.680 |
| Roggia, all starts | 1.140 | 0.995 | 0.924 |

The 100 Hz plant uses a single effective lateral slip state driven by steering and speed with 0.55 m relaxation length, smooth saturation and a shared acceleration budget. Dynamic pressure adds downforce and drag including an induced term. Grip scales with normal load to the power 0.90. Brake pressure rises and releases with 38 and 24 ms time constants. This reduced model omits individual wheel dynamics, load transfer, temperature and wear.

The filter combines pressure-based longitudinal estimates with a linearized lateral-force update above 55 m/s when sensitivity is sufficient. The simulated effective slip sensor uses the same delayed packets as the M10 sensors, with 0.000375 rad nominal noise plus bias. The model estimates combined lateral sensor bias at low lateral load. No true grip or future surface enters the estimator. The brake-only control suppresses lateral updates on the same M11 plant. Real race data does not supply this slip channel or measured grip. The filter shares a force model with the plant, so its accuracy is conditional on these assumptions.

[Initial run](initial/scores.csv) M11-20261228T083432.070256Z had six boundary excursions in cases 21 and 36. Five followed the early drop at T1–2 and one followed a drop before Roggia. Commit c730454 preserves those results. Its validation used a brake signal shifted by one step, corrected for the final study. Use the final validation for comparisons.

Final run M11-20261228T204245.906931Z advances only falling speed targets by up to 4 m, tapering the reserve between 28 and 43 m/s. All 1,560 regression attempts finished within limits. Noisy minimum clearance beyond the inset was 0.124 m. All 300 additional attempts on 30 fresh starts (seed 110003, five policies, noisy and stressed) also finished. Fresh mean T3 errors were 0.840 and 2.234 points respectively. No claims of real-car safety or optimality follow.

## Visual inspection

Select Curva Case 2, Distance, Brake only and Noisy. Jump to T3 Bend and play through T3 exit. Coral follows the new estimate. Lime shows the reference, with the ghost hidden at near overlap. Compare M10 at matching stations, then switch VER, NOR and PIA for the [held-out speed bands](bands.csv). Downforce, aerodynamic drag and reconstructed effective slip are simulated. The M11 car adds wing cascades, ducts, diffuser blades, cooling louvres, tyre markings and helmet details. Trackside stands, trees, signage and fences are illustrative. The existing sky, probe lighting and screen-space reflections retain the M10 limitations.

## Validation record

The local Lab passed dependency checks, Ruff and 77 tests with the private replay and snapshot inputs. Node verified 72 M11 pairs in both clock modes. Edge reached all 72 finishes without console warnings or errors after the renderer reuse fix. Playback, seeking, all cameras and all three telemetry controls were exercised. M5–M10 build and synchronization checks passed. V1 passed Ruff, SQLFluff and 49 tests. All 24 race replay fingerprints and 81 Power BI and Excel file hashes were unchanged. GitHub Actions runs the separate offline analytics workflow.
