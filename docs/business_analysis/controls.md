# UAT and change control

## Acceptance procedure

**Entry conditions.** Reserve an isolated database for synthetic fixtures. Identify the candidate revision, historical run ID, race, two teams, refresh timestamp and report version. Verify that the workbook and report reference the same data. Restore the 1.0 s threshold and clear any exception exclusions before reconciliation.

| Test | Reviewer and procedure | Expected result |
|---|---|---|
| T01 · FR01 | Data reviewer captures business keys, per-table counts and KPI totals. Replay the identical race snapshot. Then simulate a missing required feed. | No additional facts or changed totals. The failed run has a reason and leaves the prior version intact. |
| T02 · FR02 | Analyst loads four synthetic entries with one DNS, one DNF, a winner and a fourth-place finisher. Check a zero-start selection. In Desktop, change race and team and sum the detail rows. | Three starts, one win, one podium, one DNF. Both rates equal one third. Zero-start rates are blank. Driver totals and trend match the selections. |
| T03 · FR03 | Operations adds a 22 s lane event with missing stationary time. Compare all teams with each selected team. Repeat with nine usable stops and then with only two teams. | Lane event counts only toward total visits and lane metrics. Supported field median stays fixed across team choices. Each insufficient case has a blank benchmark and slow rate. |
| T04 · FR04 | Operations uses a valid 2.5 s field median with stops of 3.5 s and 3.6 s. Test the default and then select a higher threshold. Trace a historical flag to its pit timestamp. | Only 3.6 s flags by default. The gaps contribute 2.1 s combined excess regardless of threshold. Verify every FR04 detail field and any evidence tag. |
| T05 · FR05 | Strategist runs zero shift, a proposal outside the original stint, a four-lap compound and a supported p−2 case. Compare schedules, clean samples and actual timing. | Zero shift gives zero difference. Invalid and undersampled cases are unavailable. Valid case retains the same window and pit assumptions. Recalculate K10 and inspect extrapolation warnings. |
| T06 · FR06 | Reviewer selects one race with all teams, the same race with team A only, then team B only. Recalculate Excel from extracts. Compare SQL with unrounded report values and Excel for each selection. Recompute the memo claims using their cited filters and runs. | Exact count agreement and absolute timing error ≤0.01 s for each comparison. Verify blank states, rate numerators and denominators. Require all three sources and traceable memo evidence. |

**Record each execution** in [testing](../testing/) with test and requirement IDs, fixture or filters, expected and actual values, UTC time, run ID, tester, evidence path and pass, fail or blocked status. Distinguish automated checks from Desktop walkthroughs. A missing report observation blocks the corresponding end-to-end check.

**Defect handling.** Record the affected requirement, reproduction steps, severity, owner, impact, correction and retest evidence. Incorrect denominators, inflated counts, false scenario availability or untraceable claims block release. Repeat the affected test and downstream reconciliation against the corrected revision. Retain both observations.

**Exit conditions.** Require T01–T06 passes, historical coverage disclosure, clean rebuild, verified three pages, independent workbook, documented model limits, memo traceability, complete BA evidence and no open critical defect. Otherwise retain partial prototype status. Simulated role review confers no external approval.

## Risk and assumption register

| ID | Risk or assumption | Trigger | Response and owner |
|---|---|---|---|
| A1 | Session and driver number identify a unique entry within a race. | Conflicting driver or team mappings | Data engineer quarantines the conflict and checks the source before rerun. |
| A2 | A race median provides relevant context despite differing stop work. | Repairs or penalties documented, or small team samples | Operations compares tagged and full results, keeps sample sizes visible and avoids attributing cause. |
| A3 | A linear tyre-age relationship approximates pace locally. | Extrapolation, large baseline error or sensitivity spanning zero | Strategist identifies affected laps and requests more evidence before a timing recommendation. |
| RSK1 | Missing feeds can bias comparisons. | Rate limits, schema changes or incomplete coverage | Analyst retains the prior success, labels affected races and checks the manifest before release. |
| RSK2 | A crossed fact join can inflate counts. | Detail totals diverge after a filter | Data engineer checks entry grain and reruns T01–T03 and T06. |
| RSK3 | Report, SQL and workbook may represent different snapshots. | Refresh timestamps, filters or run IDs differ | Reviewer aligns inputs, refreshes all three and repeats T06. |
| RSK4 | Disrupted running may contaminate the pace sample. | Weather gaps, caution messages or overlapping stints | Strategist rejects ambiguous cases and documents exclusions. |

## Change request log

The following illustrative backlog entry comes from the baseline. No stakeholder has submitted or approved it.

| ID | Request and rationale | Affected measures | Proposed owner | Test impact | Disposition |
|---|---|---|---|---|---|
| CR01 | Include sprints to compare shorter race formats | Session scope, round trends, all result denominators, stop benchmarks and strategy eligibility | Project owner | Add format isolation checks and rerun T01–T06 | Deferred beyond v1 |

For future requests, record the requester and date, rationale, affected rules and measures, owner, test impact and disposition. Record approved scope changes in the [decision log](../decision_log.md) before updating the baseline and rerunning affected checks.
