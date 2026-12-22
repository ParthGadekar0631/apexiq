-- Bind each claim to the delivery. For a new refresh replace the run literal.
select r.run_id, count(distinct r.session_key) as races, count(*) as visits,
    count(p.stationary) as usable, count(p.gap) as comparable,
    count(*) filter (where p.flagged) as flags, avg(p.flagged::int) as slow_rate,
    percentile_cont(0.5) within group (order by p.stationary) as median_s,
    percentile_cont(0.95) within group (order by p.stationary) as p95_s,
    percentile_cont(0.5) within group (order by p.lane) as lane_s,
    sum(p.excess) as excess_s
from v_pit as p inner join dim_race as r using (session_key)
where r.run_id = '20261222T041430Z-73902bcf'
group by r.run_id;

select p.team_name, count(*) as visits, count(p.gap) as comparable,
    count(*) filter (where p.flagged) as flags, avg(p.flagged::int) as slow_rate,
    count(distinct p.session_key) filter (where p.flagged) as races_with_flags
from v_pit as p inner join dim_race as r using (session_key)
where r.run_id = '20261222T041430Z-73902bcf'
group by p.team_name order by slow_rate desc;

select p.date, p.full_name, p.lap_number, p.stationary, p.lane, p.benchmark, p.gap, p.review_reason
from v_pit as p inner join dim_race as r using (session_key)
where r.run_id = '20261222T041430Z-73902bcf' and p.session_key = 10006 and p.driver_number = 10;

select actual_lap, alternative_lap, n_a, n_b, observed, baseline, alternative, delta, error_s,
    low_s, high_s, warning
from v_strategy where entry_id = 10006081 and run_id = '20261222T041430Z-73902bcf'
order by alternative_lap;
