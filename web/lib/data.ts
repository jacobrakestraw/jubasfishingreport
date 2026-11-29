import postgres from "postgres";

// Server-only. The database stays closed to the public API (RLS on, no
// policies); the site reads it with the owner connection on the server.
let sql: ReturnType<typeof postgres> | null = null;
function db() {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set");
  // prepare: false is required for Supabase's pooler.
  sql ??= postgres(url, { prepare: false, max: 3, idle_timeout: 20 });
  return sql;
}

export type Latest = {
  source: string;
  station_id: string;
  metric: string;
  observed_at: Date;
  value: number;
  unit: string;
  /** value about 3 hours before the latest reading, for a trend arrow */
  prior_value: number | null;
};

export type Status = {
  source: string;
  station_id: string;
  last_attempt_at: Date;
  last_success_at: Date | null;
  latest_observed_at: Date | null;
  last_error: string | null;
};

export async function loadLatest(): Promise<Latest[]> {
  return db()<Latest[]>`
    select l.source, l.station_id, l.metric, l.observed_at, l.value, l.unit,
           (select o.value from observations o
             where o.source = l.source and o.station_id = l.station_id and o.metric = l.metric
               and o.observed_at <= l.observed_at - interval '3 hours'
             order by o.observed_at desc limit 1) as prior_value
    from latest_observations l`;
}

export async function loadStatus(): Promise<Status[]> {
  return db()<Status[]>`
    select source, station_id, last_attempt_at, last_success_at, latest_observed_at, last_error
    from gauge_status`;
}

export const key = (source: string, station: string, metric?: string) =>
  metric ? `${source}|${station}|${metric}` : `${source}|${station}`;
