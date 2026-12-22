-- One row per entry, including DNS. Never join laps directly to a result.
create or replace view v_overview as
select e.entry_id, e.session_key, e.driver_number, e.full_name, e.team_name, r.position, r.number_of_laps, r.dns, r.dnf, r.dsq,
    (r.dns is false)::int as starts,
    (r.dns is false and r.position is not distinct from 1 and r.dsq is false)::int as wins,
    (r.dns is false and (r.position between 1 and 3) is true and r.dsq is false)::int as podiums,
    (r.dns is false and r.dnf is true)::int as dnfs,
    (r.dsq is true)::int as dsqs,
    (r.dsq is null or r.dnf is null or r.dns is null)::int as missing_status
from dim_entry as e
left join fact_result as r using (entry_id);

-- Median via middle observations preserves decimal boundaries exactly.
create or replace view v_field as
with ranked as (
    select e.session_key, e.team_name, s.stop_duration,
        row_number() over (partition by e.session_key order by s.stop_duration) as rn,
        count(*) over (partition by e.session_key) as n
    from fact_stop as s inner join dim_entry as e using (entry_id)
    where s.stop_duration > 0
)
select session_key, count(*) as field_n, count(distinct team_name) as teams,
    case when count(*) >= 10 and count(distinct team_name) >= 3
        then avg(stop_duration) filter (where rn in ((n+1)/2, (n+2)/2))
    end as benchmark
from ranked group by session_key;

-- Compute benchmark across the whole race before any report selection.
create or replace view v_pit as
with eligible as (
    select e.entry_id, e.session_key, e.driver_number, e.full_name, e.team_name, s.date, s.lap_number, s.exception_reason,
        case when s.stop_duration > 0 then s.stop_duration end as stationary,
        case when s.lane_duration > 0 then s.lane_duration end as lane,
        f.benchmark, coalesce(f.field_n,0) as field_n, coalesce(f.teams,0) as teams
    from fact_stop as s inner join dim_entry as e using (entry_id)
    left join v_field as f using (session_key)
)
select entry_id, session_key, driver_number, full_name, team_name, date, lap_number, exception_reason, stationary, lane, benchmark, field_n, teams, stationary - benchmark as gap,
    stationary - benchmark > 1.0 as flagged,
    case when stationary - benchmark > 1.0 then coalesce(exception_reason,'Gap above 1 s') end as review_reason,
    case when stationary is not null and benchmark is not null
        then greatest(0, stationary - benchmark) end as excess
from eligible;

create or replace view v_strategy as
select s.entry_id, s.actual_lap, s.alternative_lap, s.compound_a, s.compound_b, s.n_a, s.n_b, s.observed, s.baseline, s.alternative, s.delta, s.error_s, s.low_s, s.high_s, s.warning, s.status, s.window_start, s.window_end, e.session_key, e.full_name, r.run_id, r.location
from scenarios as s inner join dim_entry as e using (entry_id)
inner join dim_race as r using (session_key);

create or replace view v_transition as
select s.entry_id, s.date, s.lap_number,
    exists (select 1 from fact_stint as a
        inner join fact_stint as b on b.entry_id = a.entry_id and b.stint_number = a.stint_number+1
        where a.entry_id = s.entry_id and a.lap_end = s.lap_number
        and b.lap_start = s.lap_number+1) as transition,
    l.is_pit_out_lap
from fact_stop as s left join fact_lap as l on l.entry_id = s.entry_id and l.lap_number = s.lap_number+1;

-- Aggregate independently at identical grains before joining. NULL team denotes field.
create or replace view v_scorecard as
with results as (
    select session_key, team_name, sum(starts) as starts, sum(wins) as wins,
        sum(podiums) as podiums, sum(dnfs) as dnfs, sum(dsqs) as dsqs,
        sum(podiums)::numeric / nullif(sum(starts),0) as podium_rate,
        sum(dnfs)::numeric / nullif(sum(starts),0) as dnf_rate
    from v_overview group by grouping sets ((session_key, team_name),(session_key))
    having grouping(team_name) = 1 or team_name is not null
), stops as (
    select session_key, team_name, count(*) as total, count(stationary) as usable,
        percentile_cont(0.5) within group (order by stationary) as median_s,
        percentile_cont(0.95) within group (order by stationary) as p95_s,
        percentile_cont(0.5) within group (order by lane) as lane_s,
        count(gap) as comparable, count(*) filter (where flagged) as slow,
        avg(flagged::int) as slow_rate, sum(excess) as excess_s,
        avg(flagged::int) filter (where exception_reason is null) as adjusted_rate
    from v_pit group by grouping sets ((session_key,team_name),(session_key))
    having grouping(team_name) = 1 or team_name is not null
)
select r.*, coalesce(s.total,0) as total, coalesce(s.usable,0) as usable,
    s.median_s, s.p95_s, s.lane_s, f.benchmark, coalesce(s.comparable,0) as comparable,
    coalesce(s.slow,0) as slow, s.slow_rate, s.excess_s, s.adjusted_rate
from results as r left join stops as s
    on r.session_key = s.session_key and r.team_name is not distinct from s.team_name
left join v_field as f on f.session_key = r.session_key;


