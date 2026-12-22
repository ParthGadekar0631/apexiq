# Functional requirements and traceability

The [requirements baseline](../../ApexIQ_Requirements.md) defines the six acceptance contracts. This matrix connects them to the [business objectives](README.md), proposed evidence and [test procedures](controls.md). Execution status belongs in the [test log](../testing/).

| ID | User story | Acceptance criteria | Rules | Verification |
|---|---|---|---|---|
| FR01 · BR1, BR3 | As the analyst, I can import a corrected race without duplicating its previous results. | A second load of identical input keeps the same keys, counts and calculated totals. A failed feed preserves the previous success. | R1–R3 | T01 · manifest, warehouse comparison and failure log |
| FR02 · BR1, BR2 | As principal, I can compare race outcomes for the selected team. | Race and team filters change the totals and rates. Driver rows explain wins, podiums, starts and DNFs. Show DSQs, coverage, refresh and round trend. | R3–R4, K1–K3 | T02 · Race Overview and entry detail |
| FR03 · BR2 | As operations lead, I can compare my team with the same field before and after filtering. | Separate stationary and lane metrics. The same-race benchmark survives a team selection. Show usable counts and insufficient support. | R4–R5, K4–K6 | T03 · Pit Operations and race median |
| FR04 · BR2 | As operations lead, I can trace each flag and challenge the threshold. | A flagged row identifies race, driver, lap, stationary time, benchmark, gap and review reason. The threshold changes the flags. Keep a comparison excluding documented exceptions. | R5–R6, K7–K8 | T04 · stop detail, source timestamp and exception evidence |
| FR05 · BR2 | As strategist, I can test whether stopping earlier merits investigation. | Select a supported earlier lap. Show stints, compounds, clean sample counts, actual and modeled times, error, sensitivity, warnings and limitations. Identify unavailable cases. | R7–R8, K9–K10 | T05 · Strategy Review, model output and exclusions |
| FR06 · BR3 | As reviewer, I can independently reproduce the figures used to choose the review. | Every requirement has a test. Match SQL, Excel and Power BI for three selections. Each headline links to a view, filter and run ID. | R1–R8, K1–K10 | T06 · workbook, report evidence and memo |

## Business rules

| Rule | Control |
|---|---|
| R1 · Scope | Discover 2025 sessions named Race. Use returned session keys for drivers, session results, pit events, laps, stints, race control and weather. Record which races actually loaded. |
| R2 · Recovery | Preserve raw JSON and record run ID, endpoint, parameters, fetch time, HTTP status, count, checksum, validation and failures. Retry temporary failures within limits. Quarantine conflicting keys and unresolved entries with reasons. |
| R3 · Grain | Race filters entry, entry filters each fact in one direction. An entry is a session and driver number. Aggregate stops before joining to results. A lap can match at most one inclusive stint. Review overlaps. Keep weather and control messages at session level. |
| R4 · Missing values | Keep source nulls. Flag unknown result statuses. Never turn unknown DNS into a start. Use UTC and seconds. Return blank for unsupported metrics and zero-denominator ratios. Round only for display. |
| R5 · Comparison | Compute each benchmark using the full race field before team selection. Across races, compare each stop with its own race median. Pool eligible observations when calculating a rate. |
| R6 · Exceptions | Keep all outliers in the primary figures. Link a documented exception to the specific event and its evidence before excluding it from the secondary comparison. A penalty announcement alone does not prove where it was served. |
| R7 · Eligibility | Confirm dry weather, stable green running, tyre change and pit-lap alignment with the stint transition. Remove lap one, in-laps, out-laps, missing durations and disruptions from training. Keep reasons and sample counts. Fit lap seconds against tyre age separately per compound for the same driver with at least five clean observations each. |
| R8 · Scenario | Move the actual stop from p to p−2 for the main case. Restrict alternatives to feasible laps in the original stint. Hold window, compounds, stop count and pit loss fixed. Flag ages outside training support. Explain traffic, fuel load, warm-up and rival reactions. |

## KPI catalog

| ID | Measure and unit | Calculation |
|---|---|---|
| K1 | Starts, DNFs, DNF rate | Count distinct entries with DNS false. Count DNF true among starters. Divide DNFs by starts. |
| K2 | Wins, podiums, podium rate | Among starters excluding disqualifications, count position 1 for wins and 1–3 for podiums. Divide podiums by all starts. |
| K3 | DSQs and status gaps | Count entries with DSQ true separately. Flag missing DNS, DNF or DSQ independently of the ranking. |
| K4 | Pit visits, usable stops, median and P95 in seconds | Count each session, driver and UTC pit timestamp once. Use only positive stationary durations for the usable count, median and continuous 95th percentile. |
| K5 | Lane duration in seconds | Use positive lane durations even where stationary time is missing. Includes lane travel. Net race loss cannot be inferred. |
| K6 | Field benchmark and gap in seconds | Median of valid stationary observations in the same race with at least ten observations across at least three teams. Gap equals stationary time minus benchmark. |
| K7 | Flags and slow-stop rate | Flag gap strictly above the selected threshold, default 1.0 s. Divide flagged count by valid stationary observations with supported benchmarks. |
| K8 | Excess seconds | Sum positive parts of eligible gaps, including gaps at or below the flag threshold. Zero contribution for a supported nonpositive gap. |
| K9 | Window durations and model difference in seconds | Report observed window separately, compare modeled baseline against observed for error and subtract modeled alternative from modeled baseline for the timing estimate. Positive estimates favor the alternative. |
| K10 | Sensitivity range in seconds | Subtract and add 0.2 s times the number of affected alternative laps to the estimate. If the range touches or crosses zero, a directional advantage is uncertain. This is a scenario assumption, not a confidence interval. |
