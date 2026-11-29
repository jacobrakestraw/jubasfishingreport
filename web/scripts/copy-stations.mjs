// The river/gauge list lives at the repo root so the Python puller and the
// site share one source of truth. Copy it in before dev/build.
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "..", "..", "stations.yaml");
const dest = join(here, "..", "data", "stations.yaml");
mkdirSync(dirname(dest), { recursive: true });
copyFileSync(src, dest);
console.log("copied stations.yaml");
