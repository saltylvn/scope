// Usage: tsx scripts/check-services.ts <cdk.out directory>
// Exits non-zero if any synthesized template contains a resource outside approved-services.json.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";

const outDir = process.argv[2] ?? "cdk.out";
const rules = JSON.parse(
  readFileSync(new URL("../approved-services.json", import.meta.url), "utf8"),
) as ApprovedServices;

const templates = readdirSync(outDir).filter((f) => f.endsWith(".template.json"));
if (templates.length === 0) {
  console.error(`No templates found in ${outDir}. Run cdk synth first.`);
  process.exit(2);
}

let failed = false;
for (const file of templates) {
  const problems = checkTemplate(JSON.parse(readFileSync(join(outDir, file), "utf8")), rules);
  for (const p of problems) {
    failed = true;
    console.error(`${file}: ${p.logicalId} (${p.type}) — ${p.reason}`);
  }
}
if (failed) process.exit(1);
console.log(`Approved-services check passed for ${templates.length} template(s).`);
