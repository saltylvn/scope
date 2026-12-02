import { App } from "aws-cdk-lib";
import { ScopeStack } from "../lib/scope-stack.js";

const app = new App();

// Region is fixed; the account comes from whoever deploys. Nothing here looks anything up in AWS,
// so `cdk synth` runs with no credentials.
new ScopeStack(app, "Scope", { env: { region: "us-west-2" } });
