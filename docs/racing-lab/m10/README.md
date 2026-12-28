# M10 | Rettifilo to Roggia

**Decision, 28 December 2026.** The persistent filter passed the [continuous transfer protocol](protocol.md) on run M10-20261228T080953.754785Z. Use it for the simulated T1–T5 replay. Keep M8 available for comparison, particularly when grip changes in the bend. This remains an independent partial prototype.

## Continuous evaluation

The simulator integrates a single 1,950 m segment from station 450 through 2,400. It computes one speed profile across both optimized chicanes, uses continuous progress and carries actuator state, delayed packets, estimate and variance across 1,200 m. The M7 weights and M2 physics are unchanged. The control loop runs at 20 Hz and the plant at 100 Hz.

All 1,560 runs completed. Each of 60 starts pairs one exact-grip planner with five frozen seeds for each of five PPO inputs. These are exact grip, continuous M8 with noise and M10 with clean, noisy or stressed sensors. The two noisy filters receive the same disturbance sequences. Their trajectories can diverge. Pose and actuator feedback remain precise. The synthetic sensors, uncertainty and grip levels are model assumptions.

| Measure | Continuous M8 | M10 noisy |
| --- | ---: | ---: |
| Valid runs | 300/300 | 300/300 |
| T3 grip error, percentage points | 3.677 | 1.849 |
| Roggia grip error, percentage points | 1.263 | 1.140 |
| Minimum extra clearance beyond inset | 0.046 m | 0.095 m |
| Median saving over exact-grip planner | 230.805 ms | 235.295 ms |

Mean absolute grip error fell by 49.7% through Curva Grande. Restricting to at least 70 m/s gives the same rounded result. M10 won 148 of 300 head-to-head comparisons with M8 and took a median 0.095 ms longer. The separate medians against the planner cannot be subtracted to infer a paired win. All 300 noisy M10 runs beat the planner. The 95% whole-start bootstrap interval for the median saving was 216.295–249.005 ms.

### Failure mode

M10 rejects weak brake signals and requires lateral demand to exceed measured acceleration by a speed-dependent noise margin before trusting saturation. Small corrections are damped. This reduces false corrections after T2 that otherwise persist for hundreds of metres. The confidence band is heuristic.

Five of six surface groups improved in T3. When grip actually fell there, the error rose from 5.409 to **7.248 points**. Holding the initial grip gave 6.732 points. Power-limited driving can provide no evidence of a drop. In the short patch group, Roggia error also rose from 2.195 to 2.679 points. Next evaluate additional independent sensing before relying on mid-bend detection.

## Comparison with the Italian GP

The viewer uses 196 ten-metre stations from the same 11 matched laps per driver for VER, NOR and PIA in the 2025 race, session 9912. Integrated speed is scaled to 5,793 m per lap. Speed is interpolated and braking uses the nearest binary state. The M1 traffic screen applies at the first braking zone only. Grip cannot be validated from those channels.

| Window | Mean absolute speed error | Signed bias | Brake agreement |
| --- | ---: | ---: | ---: |
| 450–1,190 m | 18.81 km/h | +13.05 km/h | 92.0% |
| 1,200–1,790 m | 17.24 km/h | +17.24 km/h | 100% |
| 1,800–2,400 m | 31.83 km/h | +11.54 km/h | 87.4% |

These figures average the six replay cases for seed 21 and three driver medians, using noisy M10. Brake agreement compares signed pedal below −0.16 with majority braking and includes coasting. Agreement on long straights says little about brake timing. Distance alignment, model speed and geometry remain approximate. The largest speed mismatch occurs in the Roggia window. The overlay does not establish a real-world racing advantage.

## Replay and rendering

Open the [build instructions](../../../racing_lab/README.md#m10--continuous-t1t5). Choose Curva Case 2, M8, Noisy, Distance and T3 Bend. Compare the two estimates against simulated truth and jump to T4 to see reacquisition. Switch between VER, NOR and PIA for the local speed gap. Time mode keeps clocks synchronized. Distance mode matches the reference station.

The front and chase views follow the coral M10 car. The lime reference car hides within 0.45 m of overlap. The Blender source builds a stylized formula car and a shared wheel in local rear-axle coordinates. Wheel spin uses distance traveled along the route. Wheels and trees use GPU instancing. The road uses a procedural normal map. A volumetric sky is rendered into a cube map at scene creation. A single trackside radiance probe approximates indirect lighting and remains fixed along the route. The moving sun shadow map follows the car. Screen-space reflections use visible depth on the road in angled cameras and can disappear at screen edges. These visual effects have no influence on grip.

[Locked starts](lock.json) · [Scores](scores.csv) · [Grouped results](summary.csv) · [Decision](decision.csv) · [Race bands](bands.csv) · [Telemetry comparisons](telemetry.csv)

## Validation record

The Lab passed dependency checks, Ruff and 69 tests including the archived score, telemetry and packet checks. M5–M9 offline build and synchronization checks passed. Node verified 54 M10 pairings in both clock modes. Edge checked all 54 finishes, all four cameras, playback, seeking and the three real telemetry selections. A desktop and narrow-screen recheck verified the camera aspect correction after changing scenarios. V1 passed Ruff, SQLFluff and 49 tests. All 24 replay fingerprints and 81 Power BI and Excel file hashes matched. GitHub Actions runs the existing offline analytics checks. The private Lab checks run locally.
