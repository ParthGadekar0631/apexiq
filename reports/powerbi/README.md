# ApexIQ in Power BI Desktop

Open [ApexIQ.pbip](ApexIQ.pbip) in Power BI Desktop for Windows. Keep the two sibling folders together. Choose **Home → Refresh** on first open, then check the coverage strip before using the report. The PBIP contains Power Query source rows. The local VertiPaq cache is excluded from Git. No service account or online publishing is needed for the snapshot.

## A three-page review

1. **Race Overview** — Select Suzuka, then McLaren. Confirm two starts and two podiums. Select Alpine instead and inspect the driver rows. The coverage strip retains the full warehouse period and latest successful load time in UTC. The round chart reacts to team and race filters.
2. **Pit Operations** — Select Suzuka on this page as well. Compare all teams, McLaren and Alpine. The benchmark stays at 2.600 s. The medians are 2.600, 2.200 and 3.650 s. At 1.0 s the three views show 3, 0 and 1 flagged stops. Clear the team filter and change the gap limit to 0.5 s to see five flags. Clear the limit to restore the default. Page filters are independent.
3. **Strategy Review** — Read the stint bounds, observed timing and sensitivity before comparing scenarios. The default compares lap 20 with lap 18. Selecting lap 19 makes the interval span zero. Selecting lap 20 gives zero difference. Only precomputed scenarios are offered. Multiple selected laps or an unsupported lap return unavailable estimates.

## Refresh options

Close the project before regenerating. The generator rewrites the managed report and semantic definitions. Preserve any hand edits separately or incorporate them in [src/bi.py](../../src/bi.py).

| Command at repository root | Behavior |
|---|---|
| `python -m src.bi` | After warehouse and scenario refresh, read PostgreSQL in one repeatable-read transaction and embed compressed JSON in M. Reopen and refresh to load the new snapshot. |
| `python -m src.bi --postgres` | Generate an import-mode project with direct PostgreSQL Power Query navigation. Use **Transform data → Edit parameters** to set ServerName and DatabaseName. Default values are 127.0.0.1:15482 and apexiq. Authenticate locally using the Database option, then refresh. |
| `python -m pytest tests/test_bi.py` | Verify page count, geometry, field bindings, relationship direction and both Power Query source modes offline. |
| `python reports/powerbi/check_schema.py` | Validate the report against Microsoft JSON schemas online. |

The PostgreSQL import option requires local credentials and a working connector. Desktop verification covers the snapshot path. Keep all credentials out of TMDL. Recheck the source terms before distributing any extract.

## Model and measures

Seven tables, five single-direction relationships and 38 explicit DAX measures. Race filters Entry. Entry filters Finish, Pit, Stint and Strategy. Tolerance is disconnected. See [relationships](ApexIQ.SemanticModel/definition/relationships.tmdl) and [Power Query and DAX definitions](ApexIQ.SemanticModel/definition/tables).

| Measures | Definition and decision rule |
|---|---|
| Coverage | All loaded races, calendar range and maximum successful warehouse load timestamp. |
| Starts, wins, podiums, DNFs, DSQs, check status | Sum one indicator per entry in v_overview. Starts require explicit DNS false. DSQs never earn wins or podiums. Check status counts rows with unknown flags. |
| Podium rate, DNF rate | Divide by starts. No starts gives a blank. |
| Stops, usable, comparable | All pit rows, positive stationary rows, and rows with valid benchmark gaps respectively. |
| Median stop, P95 stop, median lane | Median and inclusive continuous percentile of available positive stationary times. Lane has a separate positive-only median. |
| Field median and field note | Recover the fixed race-level v_pit benchmark even when a team has no usable stop. Display per race only. Fewer than ten stops or three teams leaves the reference unavailable. |
| Threshold, flagged, reason | Use one selected tolerance in seconds. No unique choice defaults to 1.0. Count gaps strictly above the tolerance. A nonblank reason retains a flagged row, prioritizing documented context. |
| Slow rate, adjusted rate, excess | Flagged divided by comparable. The adjusted rate excludes documented exceptions while keeping the original benchmark. Excess sums positive gaps across comparable rows, regardless of threshold. |
| Case title, proposed lap, stint length, sample | Resolve the single case via entry ID. Inclusive stint bounds show the observed timeline. Clean sample sizes describe the fit by compound. |
| Observed time, baseline time, alternative time, time delta, baseline error | Select one v_strategy row. Delta equals baseline minus alternative. Error equals baseline minus observed. All units are seconds. |
| Availability, age check, evidence, lower and upper bounds, sensitivity | Surface scenario validity, extrapolation and the effect of ±0.2 s per affected alternative lap. This is a sensitivity assumption, not a statistical confidence interval. |

## Repeat the Desktop checks

The delivered snapshot passed 180 assertions on 24 loaded rounds, including 54 three-way KPI comparisons. [Desktop evidence](desktop.json) includes the selected race's run ID and raw measure outputs. Review the captured [overview](../screenshots/overview.jpg), [pit operations](../screenshots/pit.jpg) and [strategy](../screenshots/strategy.jpg) pages.

Rebuild the Excel reconciliation first. Leave the refreshed report open. Use Windows with Excel, the Microsoft OLE DB Provider for Analysis Services and pywin32. With only one local Power BI model open, run the following in PowerShell from the repository root.

```powershell
$engine = Get-Process msmdsrv
$port = Get-NetTCPConnection -State Listen -OwningProcess $engine.Id | Select-Object -ExpandProperty LocalPort -Unique
.venv/Scripts/python reports/powerbi/check_desktop.py $port reports/powerbi/desktop.json
```

The script uses a temporary Excel workbook to send read-only DAX queries to the local Power BI engine via MSOLAP. It closes the temporary workbook without saving. It checks the three Suzuka filter contexts against [Excel formula evidence](../excel/comparison.json) and v_scorecard, tests seven thresholds, reproduces the stint timeline and compares supported and unsupported scenarios. Exact counts, rate tolerance 1e−10 and timing tolerance 0.01 s apply. Any mismatch raises an error before replacing [the evidence file](desktop.json). These checks exercise the semantic model. Confirm visual legibility and interactions separately in Desktop.

## References

Microsoft documents the [native report structure](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report), [semantic model project](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset), [TMDL](https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview) and [external Analysis Services connectivity](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-external-tools).

## Desktop save validation

Clear the Team slicer to restore the all-team overview if the local save opens with Ferrari and Racing Bulls. Page selections are independent.

The standard schema command requires the declared Microsoft schemas. Desktop may omit descriptor URLs, which the validator restores in memory. Use `python reports/powerbi/check_schema.py --compat` only for a separate compatibility check. After HTTP 404 it compares visualContainer 2.16 with 2.13 and report 3.5 with 3.3, checking linguisticSchemaSyncVersion separately as a nonnegative integer. Desktop diagram layout gets a local structure check. Exact validation of those two newer formats remains unavailable. Use `--root PATH` to check another extracted project without modifying the working copy.
