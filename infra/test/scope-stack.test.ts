import { readFileSync } from "node:fs";
import { App } from "aws-cdk-lib";
import { Template } from "aws-cdk-lib/assertions";
import { Vpc } from "aws-cdk-lib/aws-ec2";
import { describe, expect, it } from "vitest";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";
import { ScopeStack } from "../lib/scope-stack.js";

const rules = JSON.parse(
  readFileSync(new URL("../approved-services.json", import.meta.url), "utf8"),
) as ApprovedServices;

const synth = (stack: ScopeStack) => Template.fromStack(stack).toJSON();

describe("ScopeStack", () => {
  it("synthesizes with only approved resources", () => {
    const stack = new ScopeStack(new App(), "Scope", { env: { region: "us-west-2" } });
    expect(checkTemplate(synth(stack), rules)).toEqual([]);
  });

  it("is caught by the guard if someone adds a NAT gateway", () => {
    const stack = new ScopeStack(new App(), "Scope", { env: { region: "us-west-2" } });
    new Vpc(stack, "Vpc", { natGateways: 1, maxAzs: 1 });
    const types = checkTemplate(synth(stack), rules).map((p) => p.type);
    expect(types).toContain("AWS::EC2::NatGateway");
  });
});
