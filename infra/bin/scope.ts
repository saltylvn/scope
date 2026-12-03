import { readFileSync } from "node:fs";
import { App } from "aws-cdk-lib";
import { type DeploymentConfig, ScopeStack } from "../lib/scope-stack.js";
import { WebStack } from "../lib/web-stack.js";

const app = new App();

// Region is fixed; the account comes from whoever deploys. Nothing here looks anything up in AWS,
// so `cdk synth` runs with no credentials.
const env = { region: "us-east-2" };

// One client deployment per config file (infra/config/<name>.json); `-c deployment=<name>`.
const deployment = String(app.node.tryGetContext("deployment") ?? "client-demo");
const config = JSON.parse(
  readFileSync(new URL(`../config/${deployment}.json`, import.meta.url), "utf8"),
) as DeploymentConfig;
new ScopeStack(app, "Scope", { env, config });

// The public demo site (build plan 2.5).
new WebStack(app, "ScopeWeb", { env });
