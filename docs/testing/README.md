# Release review • local execution

**Decision — pass for the 2025 portfolio simulation.** The software passed the six required tests with known source gaps. No approval by a team, sponsor or external reviewer is implied.

## UAT execution log

All timestamps below are UTC on 22 December 2026. Automated fixture run QA-042550 used Python 3.13.1 and PostgreSQL 16. The historical run was `20261222T041430Z-73902bcf`. The reviewer was Codex with separate QA, strategy, reporting and business analysis roles. See [per-case results](cases.csv), [procedures](../business_analysis/controls.md) and [traceability](../business_analysis/functional.md).

|Test · requirement|Input and expected behavior|Observed result and evidence|UTC · runner|Status|
|---|---|---|---|---|
|T01 · FR01|Import synthetic race 42 twice. Keys, facts and totals must hold. Rebuild the 24 real races and replay.|4 results, 11 stops, 34 laps and 14 stints unchanged. Tampered file rejected. [11 historical table and view fingerprints](replay.json) matched after both passes, excluding load time.|04:25:50 pytest · 19:51:50 src.verify recheck|PASS|
|T02 · FR02|DNS, DNF, winner, fourth place. Expect three starts, one podium, one DNF.|Both rates 1/3. DNS-only team blank. [Season](../../reports/screenshots/overview.jpg) 475 starts, 72 podiums, 50 DNFs. [McLaren selection](../../reports/screenshots/mclaren.jpg) 48, 34, 3. Verified detail and trend changed.|04:25:50 pytest · 04:25 Desktop walkthrough|PASS|
|T03 · FR03|Missing stationary, lane 22 s. Preserve benchmark through team filters.|Stationary, gap, flag and excess null. Team A median 3.55 s, field fixed 2.50 s. Unsupported samples blank. [Williams selection](../../reports/screenshots/williams.jpg) shows 72/82 usable with distinct lane median. Suzuka field 2.6 s in all three T06 selections.|04:25:50 pytest · 04:23 Desktop|PASS|
|T04 · FR04|2.5 s benchmark. Flag 3.6 only at 1 s.|3.5 unflagged, 3.6 flagged with reason. One of ten. Seven live thresholds verified. [Detail](../../reports/screenshots/pit.jpg) includes driver, race, lap, timings and reason. Raw Gasly lap 24 matched [query 3](../../sql/decision.sql).|04:25:50 pytest · 04:23:09 MSOLAP|PASS|
|T05 · FR05|No shift must return zero. Reject invalid laps and fewer than five samples.|Zero delta and bounds, six invalid inputs rejected. Four clean mediums rejected. VSC, wet weather and unverified out-lap blocked. [Default](../../reports/screenshots/strategy.jpg) 2.006 s. [Lap 19 selection](../../reports/screenshots/lap19.jpg) 0.960 s with interval spanning zero.|04:25:50 pytest · 04:23 Desktop|PASS|
|T06 · FR06|Suzuka, all teams then McLaren then Alpine. Exact counts, timing within 0.01 s.|54/54 three-way comparisons passed. 180 checks in total including controls and strategy bounds. [Excel](../../reports/excel/comparison.json) · [Desktop](../../reports/powerbi/desktop.json) · [SQL](../../sql/views.sql) · [memo queries](../../sql/decision.sql).|04:21:15 Excel · 04:23:09 MSOLAP|PASS|

## Defects and exceptions

|ID and owner|Observation and impact|Disposition and retest|
|---|---|---|
|D01 · engineering · high|Season acquisition interrupted after round ten. Partial responses could be mistaken for complete races.|Resolved. Resume revalidated existing bytes and fetched missing endpoints. 169 successful responses. Corrupt-resume and previous-snapshot regression tests passed.|
|D02 · SQL · high|A null team could duplicate a field total in grouping sets. Nullable control text could fail a pilot comparison.|Resolved. Suppress null team groups, retain field contribution and guard control text. Both regressions passed.|
|D03 · BI · medium|Pilot trend lines used the same color.|Resolved. Separate teal and rust series and legend verified in the final Desktop image.|
|D04 · source · limited coverage|Miami timing gaps, Melbourne stint overlap and missing stationary values limit some comparisons.|Disclosed in [profiling](../../reports/analysis/README.md). Preserve nulls and withhold ambiguous assignments. The selected strategy case has complete context. Review again after upstream updates.|
|D05 · environment · low|An initial local PowerShell ADOMD test was blocked by antivirus.|No security changes. T06 used Excel’s installed MSOLAP provider and read-only DAX. The optional direct PostgreSQL import path has only structural checks.|

## Repeatability

Use [setup instructions](../../README.md) and the [Desktop procedure](../../reports/powerbi/README.md). Offline tests require PostgreSQL. Each integration test rolls back its own temporary schema. The saved T06 regression checks previously captured results. A live T06 rerun requires a freshly recalculated workbook and refreshed Desktop model. Revisit the memo after any source changes. [GitHub Actions run 51137627298](https://github.com/ParthGadekar0631/apexiq/actions/runs/51137627298) passed for the original public commit 03fcbd8.

## Desktop save recheck

22 December 2026 UTC · Codex · run 20261222T041430Z-73902bcf · simulated review. The original cases.csv records the earlier 47-test suite.

- D06, FR02–FR06. Desktop removed optional identifier quotes and omitted the default cross-filter property. Two tests failed on formatting. Updated the parser to verify complete field names and both endpoint keys. Added explicit rejection cases for inactive and bidirectional links. Both the release and the saved project passed geometry, binding and relationship checks.
- D07, FR06. Desktop removed descriptor schema references and used two schema versions returning HTTP 404. The release archive passed 58 exact checks. The working copy passed 60 checks including 10 compatibility checks. These cover nine visuals and one report against older schemas. See the [validator notes](../../reports/powerbi/README.md#desktop-save-validation). No project files were rewritten.
- T01–T05. [Fresh suite](recheck.xml) started 19:55:09 UTC. 49 passed, none skipped. Ruff and SQLFluff passed. [All 11 fingerprints](replay.json) matched the original after a clean 24-race rebuild and second replay. Decision SQL reproduced 112 flags from 702 observations and 16 McLaren flags across 14 races.
- T06. Excel 16.0 build 20625 recalculated 54 comparisons, passed lane independence and caught a deliberate discrepancy on a disposable edit. At 19:52:59 UTC [live Desktop evidence](desktop-recheck.json) passed 180 checks including the same 54 metrics against SQL and Excel. All three pages rendered. Saved overview filters matched SQL at 95 starts, 8 podiums and 10 DNFs. Pit Operations showed 702 usable visits of 821 and Strategy Review showed +2.006 s for lap 18.
