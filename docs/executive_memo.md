# Use the review slot to investigate recurring pit delays

**To the simulated team principal · 2025 season review · Parth Gadekar**

**Decision.** Ask the pit operations lead to review McLaren’s 16 flagged stops before changing tyre strategy. McLaren is the case team because the flags occurred across 14 races, the widest spread in the field. The public data can identify visits worth reviewing. It cannot establish fault.

| Evidence from 24 Grands Prix | What it means for the decision |
|---|---|
| McLaren had 16 flags in 75 comparable visits (21.3%). Williams also had 16, across 72 visits and 10 races. | Check whether the same circumstances recur. The small difference between team rates does not establish which crew performed better. |
| The field had 112 flags in 702 comparable visits (16.0%). Median stationary time was 2.70 s and P95 was 8.60 s. Of 821 visits, 119 lacked stationary timing. | The distribution has a long upper tail. Damage, penalties, traffic at release and differences in recorded visits could explain part of it. |
| At Suzuka, moving Piastri’s stop from lap 20 to 18 projects 2.006 s less elapsed time over laps 16–25. The pace sensitivity range is +0.606 to +3.406 s. | The baseline was 4.333 s faster than the actual window. The sensitivity exercise covers only pace, and the fit extrapolates tyre ages. Defer a strategy change. |

**Next review.** Pair each flagged visit with its race-control record and any available timing or video evidence. Label documented extra work, penalties and unresolved cases. Track the fraction of 16 visits with independently supported explanations, then report the remaining flag rate and denominator by race. Escalate a recurring pattern only after checking comparable tyre-only work.

**Trace.** [Run 20261222T041430Z-73902bcf](../reports/analysis/manifest.jsonl) · [Reproduce the figures](../sql/decision.sql). Queries 1–2 use v_pit, all teams and team groups, default gap >1 s, all exceptions retained. Query 4 uses v_strategy, entry 10006081, alternative 18. The [strategy audit](strategy.md) covers 18 medium and 32 hard training laps and a fixed 20 s pit penalty.

Independent portfolio simulation. No team affiliation, confidential telemetry or stakeholder approval.
