-- One transaction per race. Delete a race only inside its replacement transaction.
create table if not exists dim_race (
    session_key integer primary key, meeting_key integer not null unique,
    round_no integer not null check (round_no > 0), location text not null,
    date_start timestamptz not null, year integer check (year = 2025),
    session_name text check (session_name = 'Race'), run_id text not null,
    loaded_at timestamptz default now(), digest text not null
);
create table if not exists dim_entry (
    entry_id bigint primary key, session_key integer references dim_race on delete cascade,
    driver_number integer not null check (driver_number between 1 and 999),
    full_name text, team_name text, unique (session_key, driver_number),
    check (entry_id = session_key::bigint * 1000 + driver_number)
);
create table if not exists fact_result (
    entry_id bigint primary key references dim_entry on delete cascade,
    position integer, dnf boolean, dns boolean, dsq boolean, number_of_laps integer
);
create table if not exists fact_stop (
    entry_id bigint references dim_entry on delete cascade, date timestamptz,
    lap_number integer, stop_duration numeric, lane_duration numeric, exception_reason text,
    primary key (entry_id, date)
);
create table if not exists fact_stint (
    entry_id bigint references dim_entry on delete cascade, stint_number integer,
    compound text, lap_start integer, lap_end integer, tyre_age_at_start integer,
    primary key (entry_id, stint_number)
);
create table if not exists fact_lap (
    entry_id bigint references dim_entry on delete cascade, lap_number integer,
    lap_duration numeric, date_start timestamptz, is_pit_out_lap boolean,
    stint_number integer, assignment text check (assignment in ('matched','overlap','unmatched')),
    primary key (entry_id, lap_number),
    foreign key (entry_id, stint_number) references fact_stint deferrable initially deferred
);
create table if not exists race_control (
    session_key integer references dim_race on delete cascade, source_row integer,
    date timestamptz, category text, flag text, message text, lap_number integer,
    primary key (session_key, source_row)
);
create table if not exists weather (
    session_key integer references dim_race on delete cascade, date timestamptz,
    rainfall integer, track_temperature numeric, primary key (session_key, date)
);
create index if not exists stop_lap on fact_stop (entry_id, lap_number);
create index if not exists stint_bounds on fact_stint (entry_id, lap_start, lap_end);
create index if not exists team_entries on dim_entry (team_name, session_key);
create table if not exists scenarios (
    entry_id bigint references dim_entry on delete cascade, actual_lap integer, alternative_lap integer,
    compound_a text, compound_b text, n_a integer, n_b integer,
    observed float8, baseline float8, alternative float8, delta float8, error_s float8,
    low_s float8, high_s float8, warning text, status text,
    window_start integer, window_end integer, primary key (entry_id, alternative_lap)
);
