# What the timing feeds support

Run **20261222T041430Z-73902bcf** · [169 source responses](manifest.jsonl) · [24 race profiles](coverage.csv) · [column completeness](field_profile.csv)

## Scope and missingness

All 24 discovered 2025 races returned all eight feeds including the shared calendar. Each race has 10 team labels. Barcelona has 19 returned entries, every other race has 20. There are 479 unique result rows, 475 explicit starters, 24 wins, 72 podiums, 50 DNFs and 6 DSQs. All three result flags are complete. No duplicate business keys were found in keyed feeds. The 2,216 control messages are retained by source ordinal.

- All 821 pit visits have lane timing. Only 702 have stationary timing. Melbourne and Montréal account for 97 of the 119 missing stationary observations. This concentration can shift team comparisons if the mix of visits differs. The 119 are outside the stationary denominator.
- Of 26,265 lap rows, 54 lack duration and 19 lack a start time. Six results lack completed distance. Matching each known completed lap number to the timing feed finds 446 missing keys, all in Miami Gardens. The 559 Miami lap rows include three outside the known completed sequence. Subtracting raw counts would mask those gaps.
- A Melbourne overlap affects entry 9693030 at lap 2. [Stint pairs](overlaps.csv) and 40 additional unmatched laps require review. All 41 retain a null stint. Only 665 pit visits match both a transition and next-lap out flag. Monaco has zero such matches. Strategy work is restricted to the independently checked Suzuka case.

## Where to investigate

![Team flags and race timing distributions](operations.png)

[Distribution](distribution.csv) · [Team summary](team.csv) · [Race and team detail](race_team.csv) · [Review queue](review.csv)

The stationary median was 2.70 s (middle half 2.40–3.20), versus 23.121 s in the lane. P95 was 8.60 s stationary. The largest recorded stationary time was Oliver Bearman’s 29.0 s on lap 31 at Imola, 26.3 s above the race median. This warrants context before assigning a cause. Summed positive gaps reached 646.35 s. Vehicles would still incur lane travel, and some extra work may have been unavoidable.

The upper tail grew in rounds 20–22. Mexico City, São Paulo and Las Vegas each had a P95 above 13 s while their race medians were 2.80, 2.50 and 3.05 s. Only 25, 36 and 22 stops contributed respectively. A few long stops can drive this contrast. No causal season trend is established.

Williams recorded 16 flags across 10 races. McLaren recorded 16 across 14. This is a descriptive screen using a shared race benchmark. Repeated observations of the same teams, different tyre work, uneven missingness and post-hoc case selection limit inference.

## Reproduce a flagged visit

In the run folder, open `10006/pit.json`. Match car 10 at 2025-04-06 05:42:14.929 UTC to Alpine’s Pierre Gasly via drivers.json. The record shows lap 24, stationary 4.8 s and lane 26.041 s. Across 21 valid stops the field median is 2.6 s, so a gap of 2.2 s exceeds 1 s. Compare [decision query 3](../../sql/decision.sql), Excel Stops row 18 and Pit Operations with Suzuka and Alpine selected.

Two other Suzuka visits, cars 1 and 4, are tagged because each made one visit and a pit-exit incident was reviewed at notification laps 25–26 with no further investigation. The messages do not explain stationary duration. Omitting both from the rate alone changes 3/21 to 3/19 while keeping the 2.6 s field median. Other visits lack curated exception tags. Untagged does not mean routine.

## Strategy alternative

[Model audit](strategy.json) includes every training lap, exclusion, prediction and coefficient. [Interpretation](../../docs/strategy.md) compares the same window and alternative tyre ages. Use the observed total to assess absolute fit and the paired difference to compare schedules.

