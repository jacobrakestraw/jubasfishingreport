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

-- Latest value per gauge and metric, for the "Today" card.
create or replace view latest_observations as
select distinct on (source, station_id, metric)
       source, station_id, metric, observed_at, value, unit
from observations
order by source, station_id, metric, observed_at desc;
