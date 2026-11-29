-- One row per gauge reading. Re-running the puller is safe: duplicates are ignored.
create table if not exists observations (
    source       text        not null,          -- 'cdec' or 'usgs'
    station_id   text        not null,          -- e.g. 'GRL', '11446500'
    metric       text        not null,          -- 'flow', 'water_temp', 'release'
    observed_at  timestamptz not null,
    value        double precision not null,
    unit         text        not null,          -- 'cfs' or 'F' (temps are stored in F)
    fetched_at   timestamptz not null default now(),
    primary key (source, station_id, metric, observed_at)
);

create index if not exists observations_recent
    on observations (station_id, metric, observed_at desc);

-- No public API access yet; the ingester connects as the database owner.
alter table observations enable row level security;

-- Latest value per gauge and metric, for the "Today" card.
create or replace view latest_observations
with (security_invoker = true) as
select distinct on (source, station_id, metric)
       source, station_id, metric, observed_at, value, unit
from observations
order by source, station_id, metric, observed_at desc;

-- Every pull attempt per gauge, including failures, so pages can show
-- "gauge down since X" instead of silently showing old numbers.
create table if not exists gauge_status (
    source              text        not null,
    station_id          text        not null,
    last_attempt_at     timestamptz not null,
    last_success_at     timestamptz,
    latest_observed_at  timestamptz,
    last_row_count      integer     not null default 0,
    last_error          text,
    primary key (source, station_id)
);
alter table gauge_status enable row level security;
