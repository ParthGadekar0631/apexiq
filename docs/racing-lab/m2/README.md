# M2 | Monza-inspired first chicane

**Status • Simulation checks passed. Real-world timing remains unvalidated.** Independent partial prototype for Parth Gadekar. Use this environment to compare policies under shared assumptions. Keep real racing-line and driver-ranking claims blocked.

The reference completed the 450–1,200 m segment in **15.115 s**. It was 1.05–1.17 s slower than the three held-out driver medians. At the nominal 980 m station the simulation reaches 66 km/h against a pooled median near 99 km/h. The main discrepancy is the second turn and its exit. Agreement on the straight is partly expected because the controller targets a measured speed profile.

![Simulated speed and held-out M1 speed band](speed.svg)

## Validation

| Driver | Laps | Median lap speed RMSE, km/h | Derived segment median [P10, P90], s | Measured S1 median [P10, P90], s | Hybrid S1 error, s |
|---|---:|---:|---:|---:|---:|
| Verstappen | 4 | 9.27 | 14.064 [13.994, 14.119] | 27.398 [27.350, 27.437] | +1.094 |
| Norris | 4 | 9.06 | 13.968 [13.955, 14.005] | 27.325 [27.306, 27.381] | +1.167 |
| Piastri | 11 | 9.18 | 13.942 [13.910, 13.994] | 27.321 [27.285, 27.380] | +1.171 |

[Per-driver metrics](validation.csv) · [Speed bands](profiles.csv) · [Parameters and run hashes](report.json) · [Local commands](../../../racing_lab/README.md)

- Start from the [M1 two-second screen](../m1/README.md). Calibration uses laps 10, 11, 12, 15, 16, 17 and 19 for cars 1 and 4. Reserve laps 21, 25, 27 and 29 for those cars and every matched lap for 81. All were previously summarized in M1. This split tests M2 calibration within one race and cannot provide independent evidence of generalization.
- Recompute the distance anchor using calibration laps only (1,903.97 m), explaining small differences from M1. The chart pools the 19 comparison laps equally, giving Piastri more weight. Per-driver errors take the median of lap-level root mean squared speed deviations on the 10 m grid. Percentiles show empirical variation, not confidence bounds.
- Only the chicane is simulated. The **28.492 s hybrid sector-one estimate** adds the calibration median time outside the segment (13.377 s) to the simulated duration. Error is estimate minus recorded sector time. Measured time outside the window is never taken from the evaluation lap.
- Half-second speed changes at 50 ms spacing give training P10/median/P90 peak braking magnitudes of 33.8/36.4/39.7 m/s² and peak acceleration of 14.4/15.5/16.6 m/s². The simulator reaches 35.5 and 16.4 respectively. These are broad plausibility checks. Sensor timing, speed quantization and the difference between windowed and instantaneous acceleration matter.

## Geometry and decisions

The [TUMFTM dataset](https://github.com/TUMFTM/racetrack-database/tree/e59595d1f3573b30d1ded6a08984935b957688e0) provides a smoothed centerline and image-derived left and right widths. Its repository lists LGPL-3.0 and credits [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Keep source coordinates, transformed corridor, trajectory and map local. The [FIA 2025 event map](https://www.fia.com/system/files/decision-document/2025_monza_event_-_circuit_map_-_monza_2025.pdf) gives a 5,793 m centerline. The source loop measures 5,790.20 m including closure. The 2.80 m difference does not bound local error.

Use the first source point as nominal timing origin, rotate the approach to +x with +y left and keep metre scale. The start-line offset and 2025 kerbs are unverified. Fit a cubic centerline against cumulative chord distance. Sample every 0.5 m from 430 to 1,220 m, linearly interpolate widths (total 8.25–10.90 m), then offset along normals. Check continuous spacing, orientation, polygon validity and connectivity. Inset both edges by 0.20 m. No additional kerb allowance.

Gate order follows the flying entry, peak right and left curvature, then the exit. These stations are 450, 930, 974.5 and 1,200 m. Training speed minima near 920 and 948 m are useful diagnostics, not apex coordinates. Speed minima and curvature extrema need not align. Do not shift the track to force agreement.

## Physics and reference policy

The planar bicycle advances the rear axle using midpoint heading and average speed. The starting pose is centered, tangent to the approach, wheels straight, at 333.91 km/h. Commands every 50 ms specify front steering angle in radians and a signed pedal in [−1, 1]. Steering is limited to 0.48 rad and 1.45 rad/s. Each physics step clips curvature to available grip, reserves lateral demand first and limits longitudinal tyre force to the residual friction circle. Drag opposes motion. There is no reverse gear.

Assume 835 kg, 3.6 m wheelbase, 5.5 × 2 m rectangular body, air density 1.18 kg/m³, effective drag and downforce areas 1.05 and 2.85 m², constant friction coefficient 1.93, 640 kW at the wheels and a driven-axle cap of 68% of total grip. Aero forces scale with speed squared. These are illustrative parameters. The model omits transient tyre slip, yaw inertia, load transfer, elevation, energy deployment and tyre evolution.

The reference uses pure pursuit with at least 11 m lookahead and a calibration-median speed ceiling. A backward braking pass anticipates curvature over 6 m. The first attempt without that anticipation left the corridor near 972 m. Development trials varied heading smoothing and steering preview. The chosen 6 m Gaussian scale and 11 m minimum preview retained clearance without steering saturation. This is an engineering reference for M3, not an optimized line.

The swept body check buffers the convex hull of successive rectangles for intermediate rotation and arc motion. Reject any excursion, nonlocal progress jump, reverse motion, invalid gate order or timeout at 30 s. Finish on a forward crossing interpolated within the step. Minimum additional clearance was 1.56 m. The 10 ms and 5 ms runs took 15.115125 and 15.116097 s, a **0.00643%** difference against a 0.5% limit.

## Reproducibility

Run M2-20261226T213657.168657Z at d8caf29. Local repeat produced identical four CSV and two SVG files. All 26 Lab tests and 49 V1 tests passed, including circle, braking, shortcut, geometry, gate and replay checks. Ruff and SQLFluff passed. The 24-session rollback replay matched V1 and 81 Power BI and Excel file hashes stayed unchanged. GitHub Actions checks V1 separately.
