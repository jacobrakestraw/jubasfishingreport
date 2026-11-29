"""Pull the latest readings for every gauge in stations.yaml.

Usage:
    python -m ingest.main            # fetch and write to DATABASE_URL
    python -m ingest.main --dry-run  # fetch and print a summary, no database
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml

from ingest.sources import FETCHERS, Reading

ROOT = Path(__file__).resolve().parent.parent
EXTRA_KEYS = ("lat", "lon")  # passed through to fetchers that need a location


@dataclass
class GaugeResult:
    source: str
    station_id: str
    attempted_at: datetime
    readings: list[Reading] = field(default_factory=list)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return bool(self.readings)

    @property
    def latest_observed_at(self) -> datetime | None:
        return max((r.observed_at for r in self.readings), default=None)


def load_gauges(path: Path = ROOT / "stations.yaml") -> list[dict]:
    config = yaml.safe_load(path.read_text())
    seen, gauges = set(), []
    for river in config["rivers"]:
        for g in river.get("gauges", []):
            key = (g["source"], str(g["id"]))
            if key not in seen:
                seen.add(key)
                gauges.append({**g, "id": str(g["id"])})
    return gauges


def fetch_all(gauges: list[dict], days: int, pause: float = 2.0) -> list[GaugeResult]:
    results = []
    for i, g in enumerate(gauges):
        if i and g["source"] == "cdec":
            time.sleep(pause)  # be gentle with CDEC
        res = GaugeResult(g["source"], g["id"], datetime.now(timezone.utc))
        extra = {k: g[k] for k in EXTRA_KEYS if k in g}
        try:
            res.readings = FETCHERS[g["source"]](g["id"], g["params"], days=days, **extra)
            if not res.readings:
                res.error = "returned no data"
        except Exception as exc:  # one bad gauge shouldn't stop the rest
            res.error = f"failed: {exc}"[:500]
        results.append(res)
    return results


def write(results: list[GaugeResult], url: str) -> int:
    import psycopg

    readings = [r for res in results for r in res.readings]
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        inserted = 0
        if readings:
            cur.executemany(
                """insert into observations (source, station_id, metric, observed_at, value, unit)
                   values (%s, %s, %s, %s, %s, %s)
                   on conflict do nothing""",
                readings,
            )
            inserted = cur.rowcount
        # Record every attempt, including failures, so the site can say
        # "gauge down since X" instead of silently showing old numbers.
        cur.executemany(
            """insert into gauge_status (source, station_id, last_attempt_at, last_success_at,
                                         latest_observed_at, last_row_count, last_error)
               values (%(source)s, %(station_id)s, %(attempted)s,
                       case when %(ok)s then %(attempted)s end,
                       %(latest)s, %(rows)s, %(error)s)
               on conflict (source, station_id) do update set
                   last_attempt_at    = excluded.last_attempt_at,
                   last_success_at    = coalesce(excluded.last_success_at, gauge_status.last_success_at),
                   latest_observed_at = greatest(excluded.latest_observed_at, gauge_status.latest_observed_at),
                   last_row_count     = excluded.last_row_count,
                   last_error         = excluded.last_error""",
            [
                {
                    "source": res.source,
                    "station_id": res.station_id,
                    "attempted": res.attempted_at,
                    "ok": res.ok,
                    "latest": res.latest_observed_at,
                    "rows": len(res.readings),
                    "error": res.error,
                }
                for res in results
            ],
        )
        return inserted


def summarize(results: list[GaugeResult]) -> None:
    for res in results:
        latest: dict[str, Reading] = {}
        for r in res.readings:
            if r.metric not in latest or r.observed_at > latest[r.metric].observed_at:
                latest[r.metric] = r
        for metric, r in sorted(latest.items()):
            print(f"{r.source:10} {r.station_id:18} {metric:11} {r.value:>9} {r.unit:4} @ {r.observed_at:%Y-%m-%d %H:%M %z}")
        if res.error:
            print(f"WARN {res.source}:{res.station_id} {res.error}", file=sys.stderr)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--days", type=int, default=2)
    args = ap.parse_args(argv)

    results = fetch_all(load_gauges(), args.days)
    summarize(results)

    if not args.dry_run:
        url = os.environ.get("DATABASE_URL")
        if not url:
            print("DATABASE_URL not set; use --dry-run to skip the database", file=sys.stderr)
            return 2
        print(f"inserted {write(results, url)} new rows")
    # Fail the run only if nothing came back at all.
    return 0 if any(res.ok for res in results) else 1


if __name__ == "__main__":
    sys.exit(main())
