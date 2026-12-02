import { readFileSync } from "node:fs";
import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { Vpc } from "aws-cdk-lib/aws-ec2";
import { beforeAll, describe, expect, it } from "vitest";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";
import { type DeploymentConfig, ScopeStack } from "../lib/scope-stack.js";

const rules = JSON.parse(
  readFileSync(new URL("../approved-services.json", import.meta.url), "utf8"),
) as ApprovedServices;
const config = JSON.parse(
  readFileSync(new URL("../config/client-demo.json", import.meta.url), "utf8"),
) as DeploymentConfig;
const schema = JSON.parse(
  readFileSync(new URL("../../services/common/scope_common/table_schema.json", import.meta.url), "utf8"),
);

const makeStack = () =>
  new ScopeStack(new App({ context: { placeholderCode: "true" } }), "Scope", {
    env: { region: "us-west-2" },
    config,
  });

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- CloudFormation properties are untyped JSON
type Json = any;
type Resources = Record<string, { Type: string; Properties: Record<string, Json> }>;

describe("ScopeStack", () => {
  let template: Template;
  let resources: Resources;
  const ofType = (type: string) => Object.values(resources).filter((r) => r.Type === type);

  beforeAll(() => {
    template = Template.fromStack(makeStack());
    resources = template.toJSON().Resources as Resources;
  });

  it("synthesizes with only approved resources", () => {
    expect(checkTemplate(template.toJSON(), rules)).toEqual([]);
  });

  it("is caught by the guard if someone adds a NAT gateway", () => {
    const stack = makeStack();
    new Vpc(stack, "Vpc", { natGateways: 1, maxAzs: 1 });
    const types = checkTemplate(Template.fromStack(stack).toJSON(), rules).map((p) => p.type);
    expect(types).toContain("AWS::EC2::NatGateway");
  });

  it("3.1 data bucket is private and expires raw/ after 90 days", () => {
    template.hasResourceProperties("AWS::S3::Bucket", {
      PublicAccessBlockConfiguration: {
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      },
      LifecycleConfiguration: {
        Rules: Match.arrayWith([
          Match.objectLike({ Prefix: "raw/", ExpirationInDays: 90, Status: "Enabled" }),
        ]),
      },
    });
  });

  it("3.2 table is provisioned at fixed capacity inside 25/25, from the shared schema", () => {
    const table = ofType("AWS::DynamoDB::Table");
    const p = table[0]!.Properties;
    expect(p.BillingMode ?? "PROVISIONED").toBe("PROVISIONED");
    expect(p.KeySchema).toEqual([
      { AttributeName: schema.partitionKey, KeyType: "HASH" },
      { AttributeName: schema.sortKey, KeyType: "RANGE" },
    ]);
    const gsis = p.GlobalSecondaryIndexes as Json[];
    expect(gsis.map((g) => g.IndexName)).toEqual([schema.index.name]);
    const reads = p.ProvisionedThroughput.ReadCapacityUnits + gsis[0].ProvisionedThroughput.ReadCapacityUnits;
    const writes = p.ProvisionedThroughput.WriteCapacityUnits + gsis[0].ProvisionedThroughput.WriteCapacityUnits;
    expect(reads).toBeLessThanOrEqual(25);
    expect(writes).toBeLessThanOrEqual(25);
    expect(ofType("AWS::ApplicationAutoScaling::ScalableTarget")).toEqual([]);
    expect(p.TimeToLiveSpecification).toEqual({ AttributeName: schema.ttlAttribute, Enabled: true });
  });

  it("3.5 nightly workflow runs sync, transform, metrics, notify in order, on a schedule", () => {
    const machines = ofType("AWS::StepFunctions::StateMachine");
    const body = JSON.stringify(machines[0]!.Properties.DefinitionString);
    const order = ["Sync", "Transform", "Metrics", "Notify"].map((s) => body.indexOf(`\\"${s}\\":{`));
    expect(order.every((i) => i >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
    template.hasResourceProperties("AWS::StepFunctions::StateMachine", { StateMachineType: "STANDARD" });
    template.hasResourceProperties("AWS::Scheduler::Schedule", {
      ScheduleExpression: config.nightlySchedule,
      ScheduleExpressionTimezone: config.scheduleTimeZone,
    });
  });

  it("3.6 sign-in: Essentials pool, no self sign-up, three role groups, PKCE browser client", () => {
    template.hasResourceProperties("AWS::Cognito::UserPool", {
      UserPoolTier: "ESSENTIALS",
      AdminCreateUserConfig: { AllowAdminCreateUserOnly: true },
    });
    const groups = ofType("AWS::Cognito::UserPoolGroup").map((g) => g.Properties.GroupName).sort();
    expect(groups).toEqual(["lead", "member", "owner"]);
    template.hasResourceProperties("AWS::Cognito::UserPoolClient", {
      GenerateSecret: false,
      AllowedOAuthFlows: ["code"],
      AllowedOAuthFlowsUserPoolClient: true,
    });
  });

  it("3.7 API: function URL needs IAM, so only CloudFront (origin access control) can call it", () => {
    template.hasResourceProperties("AWS::Lambda::Url", { AuthType: "AWS_IAM" });
    template.hasResourceProperties("AWS::CloudFront::OriginAccessControl", {
      OriginAccessControlConfig: Match.objectLike({ OriginAccessControlOriginType: "lambda" }),
    });
    template.hasResourceProperties("AWS::CloudFront::Distribution", {
      DistributionConfig: Match.objectLike({
        CacheBehaviors: [Match.objectLike({ PathPattern: "/api/*", AllowedMethods: ["GET", "HEAD"] })],
      }),
    });
  });

  it("3.9 every function: reserved concurrency, 14-day logs, an error alarm; no VPC", () => {
    const functions = ofType("AWS::Lambda::Function");
    expect(functions.length).toBe(5);
    for (const f of functions) {
      expect(f.Properties.ReservedConcurrentExecutions).toBeGreaterThan(0);
      expect(f.Properties.VpcConfig).toBeUndefined();
      expect(f.Properties.Architectures).toEqual(["arm64"]);
      expect(f.Properties.LoggingConfig?.LogGroup).toBeDefined();
    }
    const total = functions.reduce((n, f) => n + f.Properties.ReservedConcurrentExecutions, 0);
    expect(total).toBeLessThanOrEqual(10);
    for (const g of ofType("AWS::Logs::LogGroup")) expect(g.Properties.RetentionInDays).toBe(14);
    expect(ofType("AWS::Logs::LogGroup").length).toBe(functions.length);
    const alarms = ofType("AWS::CloudWatch::Alarm");
    // One per function plus the workflow; the free tier has 10 alarms.
    expect(alarms.length).toBe(functions.length + 1);
    expect(alarms.length).toBeLessThanOrEqual(10);
    for (const a of alarms) expect(a.Properties.AlarmActions).toHaveLength(1);
  });

  it("least privilege: no IAM statement allows every resource", () => {
    const wildcards = ofType("AWS::IAM::Policy").flatMap((policy) =>
      (policy.Properties.PolicyDocument.Statement as Json[])
        .filter((st) => st.Resource === "*" || (Array.isArray(st.Resource) && st.Resource.includes("*")))
        .map((st) => st.Action),
    );
    expect(wildcards).toEqual([]);
  });
});
