# M13 | Full Monza and pit decisions

**Status · 28 December 2026 · Parth Gadekar · Partial prototype**

Stay out for this simulated 20-lap run if a stop costs 22 seconds and a tyre change is optional. All 15 matched groups support that choice. The tyres are fresher after a stop, but the largest recovery on track was 12.977 seconds. A cheaper stop can reverse the choice. This experiment cannot establish a legal Grand Prix strategy or an optimal pit window.

[Results for all 60 runs](results.csv) · [Viewer lap ledger](laps.csv) · [Local replay instructions](../../../racing_lab/README.md#m13--full-monza)

## Comparison

Each row below uses M12 PPO seed 42 on a 35°C surface. The same 40 kg fuel load, 94°C tyres with 14% prior wear and flying start apply to every plan. Stop loss is added after the lap crossing. A positive gap means slower than staying out.

| Strategy | Change after lap | Total seconds | Gap seconds | Break-even pit loss | Final fuel kg |
|---|---:|---:|---:|---:|---:|
| Stay out | — | 1936.769 | 0 | — | 3.178 |
| Early | 6 | 1949.365 | +12.595 | 9.405 | 3.211 |
| Wear rule | 10 | 1949.393 | +12.624 | 9.376 | 3.210 |
| Late | 14 | 1951.418 | +14.648 | 7.352 | 3.206 |

The wear rule changes one set when wear reaches 43% with at least five laps remaining. It uses simulated wear at the crossing, without future pace data. All five actors called for lap 11 at 25°C, lap 10 at 35°C and lap 8 at 45°C. On the hottest surface it beat both fixed stops. At 35°C the 0.028 s difference between early and wear-based stops in the viewer is too small to recommend one over the other with confidence.

The CSV uses seconds saved = stay-out time minus strategy time. Break-even loss equals seconds saved plus the common 22 s charge for a single stop. In the viewer try 9 s and 10 s for the wear rule. With no traffic or time-dependent weather, changing this charge only shifts accumulated time. Both replay cars start each displayed lap together so pace is visible. The bars retain the accumulated gap. A finished car waits for the other before advancing to the next lap.

## Decision log and assumptions

- Extend the pinned [M2 map](../m2/) with a periodic spline across the last 5 m. The local centreline measures 5790.202 m. The simulation timing plane sits at station 450 m. Ordered gates include Ascari at 3951.5, 4096.5 and 4141.5 m and Parabolica at 5136 m. These are curvature landmarks on estimated geometry. The M12 path is retained up to station 2400 m, then the controller follows the centreline.
- Freeze the verified [M12 actors](../m12/) from M12-20261228T205910.418724Z, seeds 21, 42, 63, 84 and 105. Cap route progress inputs at the M12 endpoint. Use M11 physics at 100 Hz, control at 20 Hz and clean grip observations with dry surface multiplier 1.02. Replan speeds each lap using current mass and tyre state. Carry pose, speed, pressure, slip and fuel through the wrap. Check swept boxes against nearby edges each step and interpolate timing plane crossings. Display states at 10 Hz with boundary samples within one tick.
- M12 short-sector heating reached roughly 149°C and saturated wear on a preliminary 20-lap test. M13 adds cooling of 0.003 times the tread-to-road temperature difference in °C/s. This is a sensitivity assumption. The wear fraction reduces grip via the M12 model. One generic dry tyre is used throughout. There is no fit to real tyre life or fuel telemetry.
- Mass in kg equals 798 plus remaining fuel. Flow in kg/s equals 0.002 plus 0.025 times positive applied pedal. Negative reserves invalidate the run. A stop fits a fresh 82°C set and resets grip uncertainty without refuelling. The stop is a synthetic net time adjustment with no lane driving, stationary measurement or fuel burn during the adjustment. No traffic, regulations, weather changes or rival responses are simulated.
- The comparison is exploratory. Checkpoints share training history and road conditions are synthetic. Validate cooling and fuel flow independently before extending the run or using the rule in any real strategy analysis. No V1 measures or release gates change.

## Verification

Source revisions 06143fa and 025b063 produced 60 complete runs covering 1200 laps. All 80 viewer laps were checked for ordered gates, time, wear, tyre changes and fuel. Local checks passed for Lab Ruff, dependencies, 86 Python tests, TypeScript and M5–M13 replay suites. Edge checks covered Ascari, Parabolica, camera switching, pit loss, strategy changes, out-lap jump and playback. V1 Ruff, SQLFluff, 49 tests and 24 replay fingerprints passed. All 81 tracked and local report files included in the before/after comparison retained their hashes. V1 remains on its separate worktree.
