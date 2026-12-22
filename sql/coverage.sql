-- Count recorded laps and gaps within the completed lap range separately.
with gaps as (
    select e.session_key,
        count(*) filter (where l.lap_number is null) as missing_completed
    from v_overview as e
    cross join lateral generate_series(1,e.number_of_laps) as n(lap)
    left join fact_lap as l on e.entry_id=l.entry_id and l.lap_number=n.lap
    group by e.session_key
), laps as (
    select session_key, count(*) as lap_rows, count(*)-count(lap_duration) as null_lap_s,
        count(*) filter (where assignment='overlap') as ambiguous,
        count(*) filter (where assignment='unmatched') as unmatched
    from fact_lap inner join dim_entry using (entry_id) group by session_key
), results as (
    select session_key, count(*) as entries, count(distinct team_name) as teams,
        sum(starts) as starts, sum(missing_status) as status_gaps,
        sum(number_of_laps) as completed, count(*)-count(number_of_laps) as unknown_distance
    from v_overview group by session_key
), stops as (
    select p.session_key, count(*) as stops, count(p.stationary) as usable,
        count(p.lane) as usable_lane,
        count(*) filter (where t.transition and t.is_pit_out_lap) as matched_transitions
    from v_pit as p inner join v_transition as t using (entry_id,date) group by p.session_key
)
select r.round_no, r.location, r.run_id, r.session_key,
    a.entries, a.teams, a.starts, a.status_gaps, a.completed, a.unknown_distance,
    b.lap_rows, c.missing_completed, b.null_lap_s, b.ambiguous, b.unmatched,
    d.stops,d.usable,d.usable_lane,d.matched_transitions
from dim_race as r inner join results as a using (session_key)
left join laps as b using (session_key) left join gaps as c using (session_key)
left join stops as d using (session_key)
order by r.round_no;
