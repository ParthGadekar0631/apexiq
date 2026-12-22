# Architecture and data dictionary

```mermaid
flowchart LR
  A[OpenF1 calendar] --> B[Seven feeds per GP]
  B --> C[Local JSON and checksums]
  C --> D{Schema and entry checks}
  D -->|Rejected| E[Quarantine pointer and reason]
  D -->|Complete| F[PostgreSQL race transaction]
  F --> G[Overview and fixed field views]
  F --> H[Dry window and pace fits]
  H --> I[Strategy view]
  I --> J[Power Query and DAX]
  G --> J
  F --> K[Excel formula audit]
  G --> L[SQL scorecard]
  J --> M[Three-way check]
  K --> M
  L --> M
  M --> N[Review memo]
```

```mermaid
erDiagram
  dim_race ||--|{ dim_entry : fields
  dim_race ||--o{ weather : samples
  dim_race ||--o{ race_control : messages
  dim_entry ||--|| fact_result : finishes
  dim_entry ||--o{ fact_stop : pits
  dim_entry ||--o{ fact_lap : runs
  dim_entry ||--o{ fact_stint : uses
  dim_entry ||--o{ scenarios : evaluates
  fact_stint o|--o{ fact_lap : assigns
```

## Storage contract

[Physical SQL types and constraints](../sql/schema.sql) • [Source field definitions](https://openf1.org/docs/) • [Measured null counts by column](../reports/analysis/field_profile.csv)

|Relation and source|Unique grain|Fields and use|
|---|---|---|
|dim_race · sessions|session_key|meeting_key identifies event. round_no orders the full discovery calendar by date_start. location, year and session_name describe scope. run_id is the last verified delivery, loaded_at its UTC load and digest the combined source hash.|
|dim_entry · drivers|session_key + driver_number|entry_id = 1000 × session_key + driver_number, with 1–999 allowed. full_name and team_name are session attributes. A driver can change teams.|
|fact_result · session_result|entry_id|position and number_of_laps as recorded. dns, dnf and dsq are nullable flags. No classification inferred from elapsed laps.|
|fact_stop · pit|entry_id + UTC date|lap_number, stop_duration stationary seconds, lane_duration total lane seconds. exception_reason records reviewed context. Preserve nonpositive and absent measurements at source grain.|
|fact_stint · stints|entry_id + stint_number|compound, lap_start and lap_end inclusive. tyre_age_at_start counts prior laps.|
|fact_lap · laps|entry_id + lap_number|lap_duration seconds, date_start UTC, is_pit_out_lap. Only a unique inclusive match sets stint_number. assignment distinguishes unmatched and overlapping records.|
|race_control|session_key + source_row|Preserve each message in feed order. UTC date, category, flag and lap_number describe the notification. Its lap can differ from the incident lap.|
|weather|session_key + UTC date|rainfall indicator and track_temperature in °C. No nearest-neighbor substitution.|
|scenarios · Python|entry_id + alternative_lap|actual_lap, compounds A/B and clean counts n_a/n_b. Inclusive window_start/end. Observed, baseline, alternative, paired delta, signed error_s, low_s and high_s in seconds. warning flags extrapolation and status identifies availability.|

## Reporting contract

[View definitions](../sql/views.sql) • [KPI catalog](business_analysis/functional.md)

- v_overview returns one row per entry and additive indicators. Unknown DSQ excludes position credit. v_transition verifies each pit against both adjacent stint bounds and the next out-lap. It does not turn every lane transit into a tyre change.
- v_field uses decimal middle values so strict comparisons remain exact. v_pit retains every stop, with positive measures, race benchmark, gap, flag, excess and review reason. v_scorecard joins separately aggregated results and stops by session and team. NULL team denotes field totals. Filter to one level before summing.
- v_strategy returns one row per supported schedule. Power BI filters flow Race → Entry → Finish, Pit, Stint and Strategy. The tolerance table is disconnected. Context tables and raw laps remain upstream. Avoid fact-to-fact propagation.
- Feed failures block replacement of that race. The run can therefore contain older valid partitions. Compare dim_race.run_id against the manifest before reporting. A changed race cascades to its dependent facts and invalidates any prior scenario. Refit before regenerating the report.

