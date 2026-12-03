import { Link } from "react-router";

import { Card } from "../components/Card";
import { REPO_URL } from "../components/Layout";
import { WorksWith } from "../components/WorksWith";

type Layer = "frontend" | "backend" | "brand" | "info";

const TONE: Record<Layer, string> = {
  frontend: "border-frontend bg-frontend-soft",
  backend: "border-backend bg-backend-soft",
  brand: "border-brand-border bg-brand-soft",
  info: "border-line-strong bg-surface-2",
};

function Box({ title, detail, layer }: { title: string; detail: string; layer: Layer }) {
  return (
    <div className={`rounded-card border px-3 py-2 ${TONE[layer]}`}>
      <div className="text-sm font-semibold">{title}</div>
      <div className="text-xs text-ink-2">{detail}</div>
    </div>
  );
}

function Arrow({ label }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-1 text-xs text-ink-3" aria-hidden="true">
      ↓ {label}
    </div>
  );
}

const BUDGET = [
  ["CloudFront flat-rate Free plan", "$0: 1M requests, 100 GB, no overage", "This demo: app, engine, data files"],
  ["S3", "Cents at Scope's size", "Web files, data lake (raw, curated, marts)"],
  ["Lambda", "Always free: 1M requests, 400,000 GB-seconds", "Sync, transforms, API, agents"],
  ["DynamoDB (provisioned)", "Always free: 25 GB, 25 read + 25 write units", "Settings, insights, approvals, audit"],
  ["Step Functions, Scheduler, SQS, SNS", "Always free tiers", "Nightly pipeline, schedules, alerts"],
  ["Cognito", "Always free: 10,000 monthly users", "Client sign-in"],
  ["Bedrock (later phases)", "Never free: capped by a monthly token budget", "Agent narratives"],
];

export function Architecture() {
  return (
    <>
      <header className="flex flex-col gap-1">
        <nav aria-label="Breadcrumbs" className="text-sm text-ink-3">
          <Link to="/" className="text-frontend-ink hover:underline">
            Scope
          </Link>{" "}
          › Architecture
        </nav>
        <h1 className="font-display text-2xl font-bold tracking-[-0.015em] sm:text-3xl">How this demo works</h1>
        <p className="text-ink-2">
          A static site and static data files. Every number is computed in your browser by a real SQL database, so a
          traffic spike costs nothing.
        </p>
      </header>

      <WorksWith />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="This demo">
          <div className="flex flex-col">
            <Box layer="info" title="Seed generator (Python)" detail="Three made-up companies, HubSpot- and Pipedrive-shaped, dated relative to today" />
            <Arrow label="map to one common model" />
            <Box layer="backend" title="DuckDB transforms (SQL)" detail="raw → curated → marts; metrics defined once in metrics.yaml" />
            <Arrow label="Arrow files + snapshot.json, built in CI" />
            <Box layer="brand" title="S3 + CloudFront" detail="Private bucket, origin access control, flat-rate Free plan" />
            <Arrow label="HTTPS" />
            <Box layer="frontend" title="React app in your browser" detail="Headline numbers from the snapshot; tables and drill-downs from DuckDB-Wasm in a Web Worker" />
          </div>
        </Card>
        <Card title="A client deployment (later phases)">
          <div className="flex flex-col">
            <Box layer="info" title="The client's CRM" detail="HubSpot, Pipedrive, or a connector plugged in later" />
            <Arrow label="nightly sync (Lambda, Step Functions)" />
            <Box layer="backend" title="Data lake on S3 + DuckDB in Lambda" detail="Same SQL and metric definitions as this demo" />
            <Arrow />
            <Box layer="brand" title="API, sign-in, approvals" detail="Lambda function URLs behind CloudFront, Cognito, one DynamoDB table" />
            <Arrow />
            <Box layer="frontend" title="Scope app and Slack" detail="Agents propose; people approve. Nothing writes to the CRM without approval" />
          </div>
        </Card>
      </div>

      <Card title="Free-tier budget">
        <p className="mb-3 text-sm text-ink-2">
          Scope is designed to run inside AWS always-free allowances, with a hard ceiling of $25 a year out of pocket.
          Budgets alert at 50%, 80% and 100%.
        </p>
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full text-sm" aria-label="Free-tier budget">
            <thead className="bg-surface-2 text-left text-ink-2">
              <tr>
                <th className="px-3 py-2">Service</th>
                <th className="px-3 py-2">Allowance or cost</th>
                <th className="px-3 py-2">Used for</th>
              </tr>
            </thead>
            <tbody>
              {BUDGET.map(([service, allowance, use]) => (
                <tr key={service} className="border-t border-line">
                  <td className="px-3 py-2 font-medium">{service}</td>
                  <td className="px-3 py-2">{allowance}</td>
                  <td className="px-3 py-2 text-ink-2">{use}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <p className="text-sm text-ink-2">
        Design, build plan and every decision are in the{" "}
        <a href={REPO_URL} className="text-frontend-ink hover:underline">
          public repository
        </a>
        .
      </p>
    </>
  );
}
