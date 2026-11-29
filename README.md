# JubasFishingReport

Live river conditions and fishing reports for Northern California trout and salmon rivers.

## Phase 1: data puller

A Python script pulls flow and water temperature from CDEC and USGS every 30 minutes (GitHub Actions) and stores them in Postgres (Supabase).

```
stations.yaml        rivers and the gauges that feed them
ingest/sources.py    CDEC and USGS fetchers, normalized to one Reading shape
ingest/main.py       runs every gauge, prints the latest values, writes to the database
db/schema.sql        observations table + latest_observations view
```

### Run it locally

```
pip install -r requirements.txt pytest
pytest -q
python -m ingest.main --dry-run      # fetch live data, print it, no database
```

### Hook up the database

1. Create a free Supabase project.
2. In its SQL editor, run `db/schema.sql`.
3. Copy the Postgres connection string (Settings → Database) into a GitHub repo secret named `DATABASE_URL`.
4. Actions → "Pull river data" → Run workflow. Without the secret it runs in dry-run mode.

### Gauge notes

Every gauge in `stations.yaml` is marked `verified: false` until a dry run shows it reporting. The Mokelumne still needs a public water-temperature source.
