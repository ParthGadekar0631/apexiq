# Strategy review • Oscar Piastri at Suzuka

**Collect more evidence before changing the call.** Moving the stop from lap 20 to 18 reduces modeled time by 2.006 s across laps 16–25. The model also runs 4.333 s faster than the actual window at the original stop lap. This discrepancy warrants a closer look at traffic and pit-cycle assumptions.

| Stop lap | Modeled window, s | Baseline less alternative, s | Sensitivity, s | Sign reversal |
|---:|---:|---:|---:|:---|
| 20 · actual timing policy | 950.041 | 0.000 | 0.000 to 0.000 | Control |
| 19 | 949.081 | 0.960 | −0.240 to 2.160 | Yes |
| 18 · primary | 948.035 | 2.006 | 0.606 to 3.406 | No |
| 17 | 946.904 | 3.137 | 1.537 to 4.737 | No |

The **observed** 954.374 s sums all ten actual lap durations, including the pit cycle. Each model adds one illustrative **20 s** pit penalty to ten pace predictions. This fixed assumption is independent of lane time and cancels out of paired differences. It affects the signed baseline error, calculated as modeled baseline minus observed. The window leaves at least one lap before each tested stop and five laps after the latest. The model rejects inputs outside 17–20, including any stop beyond the first stint.

## How the sample was chosen

The 2025 Japanese GP provides a clear, single tyre change for car 81. The pit record on lap 20 matches the last medium lap. The first hard lap is marked as a pit out-lap on 21. All 140 weather observations recorded zero rain. They bracketed the race without a gap over two minutes. The 25 control messages included green and chequered flags with no yellow, red or safety car intervention. The pit exit review concerned cars 1 and 4. Neither the deleted laps nor the blue flags concerned car 81.

The pipeline withholds this entire case if it encounters unreviewed disruptions, references to car 81 in control messages, deficient weather coverage, rain, ambiguous lap assignments, a mismatched tyre transition or missing window times. The [audit](../reports/analysis/strategy.json) lists lap exclusions, fit coefficients, predictions and the source run. A missing or invalid time outside the window is excluded from training.

| Compound | Actual stint | Training laps | Omitted | Fitted pace in seconds | In-sample R² |
|---|---|---|---|---|---:|
| Medium | 1–20 | 2–19 (18) | 1 standing start, 20 in-lap | 94.030 − 0.03285 × age | 0.429 |
| Hard | 21–53 | 22–53 (32) | 21 out-lap | 92.727 − 0.05242 × age | 0.688 |

Each ordinary least squares fit requires at least five clean laps and two distinct ages. Age counts completed laps on the set including the current lap, plus initial wear. Both sets started fresh. The baseline extrapolates to medium age 20 and hard age 1. Earlier calls also extrapolate to hard age 1. All fits use the same driver's full eligible stints, so the baseline check is in-sample.

For lap 18, the compound or tyre age changes on laps 19–25. Adding or subtracting 0.2 s on each of these seven laps moves the estimate by 1.4 s. This stress test does not establish statistical confidence. Falling fuel load can make older tyres appear faster, particularly when the hard stint comes later. Warm-up, traffic and rival reactions can change the result. No finishing position or points change follows from this comparison.

## Replay

After loading session 10006, run `python -m src.strategy` then `python -m pytest tests/test_strategy.py`. The database stores only supported options. A rejected case writes its reason in the audit and returns a nonzero exit code.

```sql
select r.run_id, s.*
from v_strategy as s
join dim_entry as e on e.entry_id = s.entry_id
join dim_race as r on r.session_key = e.session_key
where s.entry_id = 10006081
order by s.alternative_lap desc;
```
