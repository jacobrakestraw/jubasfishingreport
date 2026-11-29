import { readFileSync } from "node:fs";
import { key, loadLatest, loadStatus, type Latest, type Status } from "@/lib/data";
import { pacific } from "@/lib/format";
import { loadRivers } from "@/lib/stations";
import { RiverCard } from "./RiverCard";

export const revalidate = 300; // rebuild the page at most every 5 minutes

async function loadData(): Promise<{ latest: Latest[]; status: Status[] }> {
  // SAMPLE_DATA lets the page render from a JSON snapshot without a database.
  if (process.env.SAMPLE_DATA) {
    return JSON.parse(readFileSync(process.env.SAMPLE_DATA, "utf8"));
  }
  const [latest, status] = await Promise.all([loadLatest(), loadStatus()]);
  return { latest, status };
}

export default async function Home() {
  const rivers = loadRivers();
  const now = new Date();
  let data: { latest: Latest[]; status: Status[] } | null = null;
  let error: string | null = null;
  try {
    data = await loadData();
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  const latest = new Map((data?.latest ?? []).map((l) => [key(l.source, l.station_id, l.metric), l]));
  const status = new Map((data?.status ?? []).map((s) => [key(s.source, s.station_id), s]));
  const lastCheck = (data?.status ?? [])
    .map((s) => new Date(s.last_attempt_at))
    .sort((a, b) => b.getTime() - a.getTime())[0];

  return (
    <main>
      <header className="site-head">
        <h1>JubasFishingReport</h1>
        <p>
          River conditions for NorCal trout and salmon water.
          {lastCheck && <> Gauges last checked {pacific(lastCheck)}.</>}
        </p>
        <nav>
          {rivers.map((r) => (
            <a key={r.slug} href={`#${r.slug}`}>{r.name.replace(" River", "")}</a>
          ))}
        </nav>
      </header>

      {error && (
        <div className="banner">
          Couldn&apos;t load readings right now ({error}). Gauge data is unavailable; nothing below is current.
        </div>
      )}

      {rivers.map((river) => (
        <RiverCard key={river.slug} river={river} latest={latest} status={status} now={now} />
      ))}

      <footer>
        Every number shows where it came from and when it was measured. Government gauge data is provisional and
        can be revised. &ldquo;Stale&rdquo; means the gauge hasn&apos;t reported in over 3 hours (6 for dam releases);
        &ldquo;No data&rdquo; means it returned nothing on the last check.
      </footer>
    </main>
  );
}
