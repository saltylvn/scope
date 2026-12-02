import { App } from "aws-cdk-lib";
import { ScopeStack } from "../lib/scope-stack.js";
import { WebStack } from "../lib/web-stack.js";

const app = new App();

// Region is fixed; the account comes from whoever deploys. Nothing here looks anything up in AWS,
// so `cdk synth` runs with no credentials.
new ScopeStack(app, "Scope", { env: { region: "us-west-2" } });
// The public demo site (build plan 2.5).
new WebStack(app, "ScopeWeb", { env: { region: "us-west-2" } });
