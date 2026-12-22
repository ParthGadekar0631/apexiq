# Suzuka reconciliation

[Open the workbook](Suzuka.xlsx) and recalculate in Excel. **Audit** compares 18 measures for the field, McLaren and Alpine, all restricted to session 10006. The SQL reference comes from `v_scorecard` with the default 1.0 s threshold. Counts match exactly, times allow 0.01 s and rates allow 0.000000001 in decimal units. Differences use unrounded values.

The **Metrics** sheet calculates from separate result and stop extracts. The field median uses the entire race, including flagged observations. **Stops** retains the two pit-exit annotations, with a secondary slow rate omitting those visits. Inspect row 18 for Pierre Gasly on lap 24 and compare its stationary time with the field benchmark in Metrics B5.

**Scope.** This independently checks calculations from the same underlying warehouse facts. The [comparison log](comparison.json) records the snapshot digest, run, check time, SQL values and workbook formula evaluations. Power BI validation is separate. Excel and SQL agreement alone cannot close T06.

## Repeat

1. With the database populated, run `python -m src.excel --native` from the project environment on Windows. The generator reads a single repeatable-read snapshot and replaces the workbook and log after successful verification. It uses the Codex bundled Node runtime with `@oai/artifact-tool` (tested with runtime 26.1123.915.0). Set `APEX_NODE_HOME` to the directory containing `bin` and `node_modules` if discovery fails. Older cached runtimes may reject PERCENTILE over a range containing blank formulas.
2. The native option opens a disposable copy in Microsoft Excel, recalculates, checks 54 comparisons and scans formula errors. It clears one stationary observation to test lane independence, then substitutes 10 seconds to confirm the slow-stop check fails. The copy closes without saving. Omitting the flag runs the formula engine only.
3. Without the authoring runtime, open the supplied file in Excel and use Ctrl+Alt+F9. Compare the expected columns to the following query for the same ingestion run.

```sql
select * from v_scorecard
where session_key = 10006
  and (team_name is null or team_name in ('McLaren', 'Alpine'))
order by team_name desc nulls first;
```
