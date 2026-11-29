import type { Latest, Status } from "@/lib/data";
import { key } from "@/lib/data";
import { METRIC_LABELS, METRIC_ORDER, STALE_AFTER_HOURS, ago, formatValue, pacific, trend } from "@/lib/format";
import { SOURCE_NAMES, metricsOf, sourceUrl, type Gauge, type River } from "@/lib/stations";

type Row = {
  gauge: Gauge;
  metric: string;
  reading?: Latest;
  status?: Status;
  state: "live" | "stale" | "missing";
};

function buildRows(river: River, latest: Map<string, Latest>, status: Map<string, Status>, now: Date): Row[] {
  const rows: Row[] = [];
  for (const gauge of river.gauges) {
    for (const metric of metricsOf(gauge)) {
      const reading = latest.get(key(gauge.source, gauge.id, metric));
      const st = status.get(key(gauge.source, gauge.id));
      let state: Row["state"] = "missing";
      if (reading) {
        const ageHrs = (now.getTime() - new Date(reading.observed_at).getTime()) / 3_600_000;
        state = ageHrs > (STALE_AFTER_HOURS[metric] ?? 3) ? "stale" : "live";
      }
      rows.push({ gauge, metric, reading, status: st, state });
    }
  }
  return rows.sort((a, b) => METRIC_ORDER.indexOf(a.metric) - METRIC_ORDER.indexOf(b.metric));
}

const STATE_LABEL = { live: "Live", stale: "Stale", missing: "No data" } as const;

export function RiverCard({ river, latest, status, now }: {
  river: River;
  latest: Map<string, Latest>;
  status: Map<string, Status>;
  now: Date;
}) {
  const rows = buildRows(river, latest, status, now);
  const water = rows.filter((r) => ["flow", "release", "water_temp"].includes(r.metric));
  const weather = rows.filter((r) => !["flow", "release", "water_temp"].includes(r.metric));
  const problems = rows.filter((r) => r.state !== "live").length;

  return (
    <section className="card" id={river.slug}>
      <header className="card-head">
        <div>
          <h2>{river.name}</h2>
          <p className="species">{river.species.join(" · ")}</p>
        </div>
        <span className={`pill ${problems ? "pill-warn" : "pill-ok"}`}>
          {problems ? `${problems} reading${problems > 1 ? "s" : ""} stale or missing` : "All readings live"}
        </span>
      </header>

      <Table title="Water" rows={water} now={now} />
      <Table title="Weather" rows={weather} now={now} />
    </section>
  );
}

function Table({ title, rows, now }: { title: string; rows: Row[]; now: Date }) {
  if (!rows.length) return null;
  return (
    <table>
      <caption>{title}</caption>
      <thead>
        <tr>
          <th>Reading</th>
          <th>Value</th>
          <th>Measured</th>
          <th>Source</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={`${r.gauge.source}-${r.gauge.id}-${r.metric}`} className={`row-${r.state}`}>
            <td>{METRIC_LABELS[r.metric] ?? r.metric}</td>
            <td className="value">
              {r.reading ? (
                <>
                  {formatValue(r.metric, r.reading.value, r.reading.unit)}
                  <span className="trend">{trend(r.metric, r.reading.value, r.reading.prior_value)}</span>
                </>
              ) : (
                "—"
              )}
            </td>
            <td>
              {r.reading ? (
                <span title={pacific(new Date(r.reading.observed_at))}>
                  {ago(new Date(r.reading.observed_at), now)}
                </span>
              ) : (
                <MissingDetail status={r.status} now={now} />
              )}
            </td>
            <td>
              <a href={sourceUrl(r.gauge)} target="_blank" rel="noreferrer">
                {SOURCE_NAMES[r.gauge.source]} · {r.gauge.label ?? r.gauge.id}
              </a>
            </td>
            <td>
              <span className={`state state-${r.state}`}>{STATE_LABEL[r.state]}</span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function MissingDetail({ status, now }: { status?: Status; now: Date }) {
  if (!status) return <span className="muted">Not checked yet</span>;
  const lastOk = status.last_success_at ? `last data ${ago(new Date(status.last_success_at), now)}` : "never reported";
  return (
    <span className="muted" title={status.last_error ?? undefined}>
      {lastOk}; checked {ago(new Date(status.last_attempt_at), now)}
    </span>
  );
}
