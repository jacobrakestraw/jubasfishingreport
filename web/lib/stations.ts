import { readFileSync } from "node:fs";
import { join } from "node:path";
import { parse } from "yaml";

export type Gauge = {
  source: "cdec" | "usgs" | "open-meteo";
  id: string;
  label?: string;
  params: string[];
  verified?: boolean;
  lat?: number;
  lon?: number;
};

export type River = {
  slug: string;
  name: string;
  species: string[];
  gauges: Gauge[];
};

export function loadRivers(): River[] {
  const text = readFileSync(join(process.cwd(), "data", "stations.yaml"), "utf8");
  const config = parse(text) as { rivers: River[] };
  return config.rivers.map((r) => ({
    ...r,
    gauges: r.gauges.map((g) => ({ ...g, id: String(g.id) })),
  }));
}

/** "flow:20" -> "flow" */
export function metricsOf(g: Gauge): string[] {
  return g.params.map((p) => p.split(":")[0]);
}

export const SOURCE_NAMES: Record<Gauge["source"], string> = {
  cdec: "CA DWR (CDEC)",
  usgs: "USGS",
  "open-meteo": "Open-Meteo",
};

export function sourceUrl(g: Gauge): string {
  switch (g.source) {
    case "cdec":
      return `https://cdec.water.ca.gov/dynamicapp/staMeta?station_id=${g.id}`;
    case "usgs":
      return `https://waterdata.usgs.gov/monitoring-location/USGS-${g.id}/`;
    case "open-meteo":
      return `https://open-meteo.com/en/docs#latitude=${g.lat}&longitude=${g.lon}`;
  }
}
