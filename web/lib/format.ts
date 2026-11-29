export const METRIC_LABELS: Record<string, string> = {
  flow: "Flow",
  release: "Dam release",
  water_temp: "Water temp",
  air_temp: "Air temp",
  wind: "Wind",
  gust: "Gusts",
  precip: "Rain (last hr)",
  pressure: "Pressure",
};

export const METRIC_ORDER = ["flow", "release", "water_temp", "air_temp", "wind", "gust", "precip", "pressure"];

/** How old a reading can be before we call it stale, in hours. */
export const STALE_AFTER_HOURS: Record<string, number> = {
  flow: 3,
  release: 6,
  water_temp: 3,
  air_temp: 3,
  wind: 3,
  gust: 3,
  precip: 3,
  pressure: 3,
};

export function formatValue(metric: string, value: number, unit: string): string {
  if (unit === "cfs") return `${Math.round(value).toLocaleString("en-US")} cfs`;
  if (unit === "F") return `${value.toFixed(1)}°F`;
  if (unit === "mph") return `${Math.round(value)} mph`;
  if (unit === "in") return `${value.toFixed(2)} in`;
  if (unit === "hPa") return `${Math.round(value)} hPa`;
  return `${value} ${unit}`;
}

export function ago(date: Date, now: Date): string {
  const mins = Math.round((now.getTime() - date.getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return `${hrs} hr ago`;
  return `${Math.round(hrs / 24)} days ago`;
}

export function pacific(date: Date): string {
  return date.toLocaleString("en-US", {
    timeZone: "America/Los_Angeles",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** Arrow for flow and temperature trends; small changes count as steady. */
export function trend(metric: string, value: number, prior: number | null): string {
  if (prior == null || !["flow", "release", "water_temp"].includes(metric)) return "";
  const delta = value - prior;
  const threshold = metric === "water_temp" ? 0.5 : Math.max(25, prior * 0.05);
  if (Math.abs(delta) < threshold) return "→ steady";
  return delta > 0 ? "↑ rising" : "↓ dropping";
}
