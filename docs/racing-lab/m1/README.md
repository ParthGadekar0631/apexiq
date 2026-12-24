# M1 | Monza first chicane

**Complete for the 2025 Race pilot.** Racing Lab remains a partial prototype. Independent analysis by Parth Gadekar. Session 9912, 7 September 2025.

All three cars entered the comparison window at similar speeds. Piastri's median brake transition appears earlier, but the sample intervals overlap. The estimated segment medians span only 0.06 s. These data support a range of reference speeds for simulation. They cannot identify the fastest driver, precise braking points or an optimal lateral path.

![First chicane telemetry comparison](comparison.svg)

| Driver | Speed at 450 m | Brake onset bounds | Lowest sampled speed | Speed at 1,200 m | Segment median [Q1, Q3] |
|---|---:|---:|---:|---:|---:|
| Verstappen | 334.4 | 748–765 m | 71 | 250.5 | 14.002 [13.978, 14.043] s |
| Norris | 333.4 | 744–765 m | 70 | 252.7 | 13.981 [13.977, 14.019] s |
| Piastri | 334.0 | 736–753 m | 71 | 252.2 | 13.942 [13.926, 13.952] s |

Speeds are medians in km/h. Bounds are separate medians of the last brake-off and first brake-on distances. Times are derived from distance crossings. Three decimals aid reproduction and do not imply millisecond accuracy.

## Selection and sensitivity

[Eligibility waterfall](waterfall.csv) · [Driver by lap audit](laps.csv) · [Quartiles](summary.csv) · [Distance bands](bands.csv) · [Input and output hashes](manifest.json)

We screened laps 5–30 of 53 on first-stint mediums fitted fresh. The gap checks retained 13 per driver. Traffic was classified for all 13, with 12 per driver eligible at 2 s. Matching by race lap left 10, 11, 12, 15, 16, 17, 19, 21, 25, 27 and 29. No matched first sector showed DRS activation.

| Minimum ahead gap | Shared laps | VER median s | NOR median s | PIA median s |
|---|---:|---:|---:|---:|
| 1 s | 12 | 14.005 | 13.983 | 13.942 |
| 2 s | 11 | 14.002 | 13.981 | 13.942 |
| 3 s | 10 | 14.005 | 13.981 | 13.939 |

Matching limits race phase and tyre age differences. Fuel loads, tyre condition, setup, tow and traffic between updates remain uncontrolled. Repeated laps share one race. Keep Piastri out of model fitting and reserve additional untouched data for blind evaluation because these summaries have been inspected.

## Decisions and data dictionary

1. **Sources.** [OpenF1](https://openf1.org/docs/) returned 29,611 car and 30,700 location samples per driver including idle periods. Interval rows numbered 286, 915 and 1,157 respectively. No repeated timestamps within a driver and feed. Use checksum-verified [V1 context](../../../reports/analysis/manifest.jsonl). Response bytes, original timestamps and attempt logs stay local.
2. **Timing.** Assign samples to half-open UTC windows between consecutive starts. Reject duplicate lap keys, nonmonotone starts, missing boundaries, invalid sector timing and differences above 0.25 s between start spacing and reported duration. The final lap lacks a subsequent start. Bracketing samples support endpoint interpolation. Exclude gaps over 1 s in full-lap car data or sector-one location, invalid coordinates, speeds or controls, and unresolved first brake transitions. Matched maximum gaps were 1.00 and 0.82 s. Maximum nearest location timestamp difference was about 0.24 s. Location checks coverage only.
3. **Conditions.** Require an explicit start, one matching stint, no pit in/out, no deleted lap by message car and lap, session start confirmed, no unresolved caution and bracketing zero-rain observations at most 65 s apart. Review control vocabulary before reuse elsewhere. First brake-on must occur between 4 and 12 seconds. DRS codes 10, 12 and 14 flag use.
4. **Traffic.** Use the smallest valid interval within three seconds either side of first brake-on. Also screen the preceding four seconds of other timing-line crossings, including backmarkers. Use the smaller gap. A confirmed first crossing for the race lap plus a zero or null leader update within one second of the line identifies the leader. For a leader a blank gap means no crossing in the lookback. Unknown traffic fails separately. The signed interval offset belongs to the selected feed update even if the crossing gap is smaller.
5. **Distance.** Integrate speed divided by 3.6 using trapezoids. Retain raw metres and signed residual against the [5,793 m circuit](https://www.formula1.com/en/racing/2025/italy). Reject absolute residuals over 2%. Matched integrated laps were about 39–61 m short. Scale each eligible Verstappen sector-one distance by 5,793 divided by its integrated lap length. Their median gives the shared 1,903.87 m sector anchor. Scale each first sector to this estimate. The 450–1,200 m window spans approach, braking and acceleration. These are assumed analysis gates.
6. **Plots.** Sample every 10 m. Interpolate speed, throttle and elapsed time linearly within accepted gaps. Use nearest samples for binary brake and gear. Retain maximum absolute sample age per lap. Pointwise quartiles use nearest order statistics to preserve discrete states. Scalar quartiles use linear interpolation. Minimum speed uses measured samples. Elapsed time starts at the timing line. Segment time subtracts the estimated 450 m crossing from the 1,200 m crossing. Blank audit fields indicate unavailable or unprocessed values. Read reasons, traffic and eligibility together.

## Verification

At revision 1b29d5a the Verstappen run M1-20261224T065445.580343Z preceded comparison M1-20261224T065447.409770Z. [Local replay](../../../racing_lab/README.md) matched four CSV and twelve SVG hashes on Windows. Individual sample plots stay local. Lab Ruff, dependency checks and 20 tests passed. V1 Ruff, SQLFluff, 49 tests and the 24-session rollback replay passed. GitHub Actions covers V1. M2 requires independently verified track edges and vehicle assumptions.
