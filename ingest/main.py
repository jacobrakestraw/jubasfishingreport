"""Pull the latest gauge readings for every river in stations.yaml.

Usage:
    python -m ingest.main            # fetch and write to DATABASE_URL
    python -m ingest.main --dry-run  # fetch and print a summary, no database
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import yaml

from ingest.sources import FETCHERS, Reading

ROOT = Path(__file__).resolve().parent.parent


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


def fetch_all(gauges: list[dict], days: int) -> tuple[list[Reading], list[str]]:
    readings, errors = [], []
    for i, g in enumerate(gauges):
        if i:
            time.sleep(2)  # be gentle with CDEC
        try:
            got = FETCHERS[g["source"]](g["id"], g["params"], days=days)
            readings.extend(got)
            if not got:
                errors.append(f"{g['source']}:{g['id']} returned no data")
        except Exception as exc:  # one bad gauge shouldn't stop the rest
            errors.append(f"{g['source']}:{g['id']} failed: {exc}")
    return readings, errors


def write(readings: list[Reading], url: str) -> int:
    import psycopg

    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.executemany(
            """insert into observations (source, station_id, metric, observed_at, value, unit)
               values (%s, %s, %s, %s, %s, %s)
               on conflict do nothing""",
            readings,
        )
        return cur.rowcount


def summarize(readings: list[Reading]) -> None:
    latest: dict[tuple, Reading] = {}
    for r in readings:
        key = (r.source, r.station_id, r.metric)
        if key not in latest or r.observed_at > latest[key].observed_at:
            latest[key] = r
    for (src, sid, metric), r in sorted(latest.items()):
        print(f"{src:5} {sid:9} {metric:11} {r.value:>9} {r.unit:3}  @ {r.observed_at:%Y-%m-%d %H:%M %z}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--days", type=int, default=2)
    args = ap.parse_args(argv)

    readings, errors = fetch_all(load_gauges(), args.days)
    summarize(readings)
    for e in errors:
        print(f"WARN {e}", file=sys.stderr)

    if not args.dry_run:
        url = os.environ.get("DATABASE_URL")
        if not url:
            print("DATABASE_URL not set; use --dry-run to skip the database", file=sys.stderr)
            return 2
        print(f"inserted {write(readings, url)} new rows")
    # Fail the run only if nothing came back at all.
    return 0 if readings else 1


if __name__ == "__main__":
    sys.exit(main())
