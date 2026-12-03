/** "Works with what you already use": a slowly moving row of the systems Scope connects to,
 * influenced by runkiri.com (owner, 2026-12-03). Names only; the line under the row says honestly
 * what works today and what is still on the build plan.
 * The row pauses on hover and focus, and stands still for people who ask for reduced motion. */
type Item = { name: string; tone: "brand" | "info" | "caution" | "ai" };

const ITEMS: Item[] = [
  { name: "HubSpot", tone: "brand" },
  { name: "Pipedrive", tone: "brand" },
  { name: "Your AWS account", tone: "caution" },
  { name: "Slack", tone: "info" },
  { name: "MCP servers", tone: "ai" },
  { name: "Amazon Bedrock", tone: "ai" },
  { name: "CSV and Parquet", tone: "caution" },
  { name: "Any browser", tone: "info" },
];

const SWATCH = { brand: "bg-brand-solid", info: "bg-info", caution: "bg-caution yellow-edge", ai: "bg-ai" } as const;

function Row({ hidden }: { hidden?: boolean }) {
  return (
    <ul aria-hidden={hidden || undefined} className="works-row flex shrink-0 items-center gap-3 pr-3">
      {ITEMS.map((i) => (
        <li key={i.name} className="flex shrink-0 items-center gap-2.5 rounded-full border border-line bg-surface px-4 py-2">
          <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-[2px] ${SWATCH[i.tone]}`} />
          <span className="text-sm font-semibold text-ink">{i.name}</span>
        </li>
      ))}
    </ul>
  );
}

export function WorksWith() {
  return (
    <section aria-labelledby="works-with" className="flex flex-col gap-3">
      <h2 id="works-with" className="label flex items-center gap-2 text-ink-3">
        <span aria-hidden="true" className="h-2 w-2 rounded-[2px] bg-brand-solid" />
        Works with what you already use
      </h2>
      <div className="works-run overflow-hidden" tabIndex={0} aria-label="Systems Scope works with">
        <div className="works-move flex w-max">
          <Row />
          <Row hidden />
        </div>
      </div>
      <p className="text-xs text-ink-3">
        Today: HubSpot- and Pipedrive-shaped data mapped to one model, running on AWS always-free. On the build plan: live CRM sync, AI agents through Amazon Bedrock and MCP servers (Phase 5), Slack (Phase 7).
      </p>
    </section>
  );
}
