/* global console, process */
// Copy the browser's demo files from `make demo-data` (dist/demo) into public/demo.
// Only what the browser loads: companies.json, metrics.json, and per company snapshot.json,
// health.json, reviews.json, insights.json, readiness.json, agents.json, slack.json and marts/*.arrow. The Parquet copies and curated tables stay in the lake.
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const from = resolve(here, "../../../dist/demo");
const to = resolve(here, "../public/demo");

if (!existsSync(join(from, "companies.json"))) {
  console.error(`No demo data at ${from}. Run \`make demo-data\` from the repository root first.`);
  process.exit(1);
}
rmSync(to, { recursive: true, force: true });
mkdirSync(to, { recursive: true });
for (const file of ["companies.json", "metrics.json"]) cpSync(join(from, file), join(to, file));
let count = 0;
for (const org of readdirSync(from, { withFileTypes: true }).filter((d) => d.isDirectory())) {
  mkdirSync(join(to, org.name, "marts"), { recursive: true });
  for (const file of ["snapshot.json", "health.json", "reviews.json", "insights.json", "readiness.json", "agents.json", "slack.json"]) cpSync(join(from, org.name, file), join(to, org.name, file));
  for (const mart of readdirSync(join(from, org.name, "marts")).filter((f) => f.endsWith(".arrow"))) {
    cpSync(join(from, org.name, "marts", mart), join(to, org.name, "marts", mart));
    count++;
  }
}
console.log(`copied demo data: ${count} marts`);
