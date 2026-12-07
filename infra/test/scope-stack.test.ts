import { readFileSync } from "node:fs";
import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { Vpc } from "aws-cdk-lib/aws-ec2";
import { beforeAll, describe, expect, it } from "vitest";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";
import { bedrockModelArns, type DeploymentConfig, mcpAllowlist, schedulerCron, ScopeStack } from "../lib/scope-stack.js";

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
    env: { region: "us-east-2" },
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
        CacheBehaviors: [Match.objectLike({ PathPattern: "/api/*", CachePolicyId: Match.anyValue() })],
      }),
    });
  });

  it("4.1 CloudFront passes PUT to the API and only turns 404 into the app", () => {
    const [cdn] = ofType("AWS::CloudFront::Distribution");
    const dist = cdn!.Properties.DistributionConfig;
    const api = dist.CacheBehaviors.find((b: Json) => b.PathPattern === "/api/*");
    expect(api.AllowedMethods).toEqual(expect.arrayContaining(["GET", "PUT", "OPTIONS"]));
    // A 403 from the API (a member on an owner route) must reach the app as a 403.
    expect(dist.CustomErrorResponses.map((e: Json) => e.ErrorCode)).toEqual([404]);
    // So S3 must answer 404 for a missing path: CloudFront may list the site bucket.
    const policies = ofType("AWS::S3::BucketPolicy").map((p) => JSON.stringify(p.Properties.PolicyDocument));
    expect(policies.some((p) => p.includes("s3:ListBucket") && p.includes("cloudfront.amazonaws.com"))).toBe(true);
  });

  it("4.3 pipeline and API know the company's time zone", () => {
    const fns = ofType("AWS::Lambda::Function").filter((f) => f.Properties.Environment?.Variables?.ORG_ID);
    expect(fns.length).toBe(6);
    for (const f of fns) expect(f.Properties.Environment.Variables.TIME_ZONE).toBe(config.timeZone);
  });

  it("3.9 every function: reserved concurrency, 14-day logs, an error alarm; no VPC", () => {
    const functions = ofType("AWS::Lambda::Function");
    expect(functions.length).toBe(6);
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

  it("5.1 agents: no Bedrock permission and no model spend unless the deployment turns models on", () => {
    const fns = ofType("AWS::Lambda::Function").filter((f) => f.Properties.Handler === "scope_agents.lambdas.handler");
    expect(fns).toHaveLength(1);
    const [agents] = fns as [(typeof fns)[number]];
    expect(agents.Properties.Environment.Variables.MODEL_PROVIDER).toBe("none");
    expect(agents.Properties.ReservedConcurrentExecutions).toBe(1);
    expect(JSON.stringify(template.toJSON())).not.toContain("bedrock:");
    expect(ofType("AWS::Budgets::Budget")).toHaveLength(0);
    expect(ofType("AWS::Budgets::BudgetsAction")).toHaveLength(0);
  });

  it("5.3 one schedule per scheduled agent, in the company's time zone", () => {
    const agentSchedules = ofType("AWS::Scheduler::Schedule").filter((s) =>
      String(s.Properties.Description).startsWith("Scope agent"),
    );
    expect(agentSchedules).toHaveLength(4);
    for (const s of agentSchedules) expect(s.Properties.ScheduleExpressionTimezone).toBe(config.timeZone);
    expect(schedulerCron("15 6 * * 1-5")).toBe("cron(15 6 ? * MON-FRI *)");
    expect(schedulerCron("40 7 * * 1")).toBe("cron(40 7 ? * MON *)");
    expect(schedulerCron("30 6 * * *")).toBe("cron(30 6 * * ? *)");
  });
});

describe("ScopeStack with models on", () => {
  const on = new ScopeStack(new App({ context: { placeholderCode: "true" } }), "ScopeOn", {
    env: { account: "111122223333", region: "us-east-2" },
    config: { ...config, alarmEmail: "owner@example.com", agents: { modelProvider: "bedrock", monthlyBudgetUsd: 1 } },
  });
  const json = Template.fromStack(on).toJSON() as { Resources: Resources };
  const all = Object.values(json.Resources);

  it("5.1 IAM allows InvokeModel on the approved model ARNs only", () => {
    const statements = all
      .filter((r) => r.Type === "AWS::IAM::Policy")
      .flatMap((p) => p.Properties.PolicyDocument.Statement as Json[])
      .filter((st) => JSON.stringify(st.Action).includes("bedrock:"));
    expect(statements).toHaveLength(1);
    const resources = statements[0]?.Resource;
    expect(resources).toEqual(bedrockModelArns("111122223333", "us-east-2"));
    for (const arn of resources as string[]) {
      expect(arn).toMatch(/nova-(micro|lite|2-lite)/);
      expect(arn).not.toContain("*");
    }
  });

  it("5.2 a Bedrock-only budget emails the owner at 80% and 100%", () => {
    const budgets = all.filter((r) => r.Type === "AWS::Budgets::Budget");
    expect(budgets).toHaveLength(1);
    const [budget] = budgets as [(typeof budgets)[number]];
    expect(budget.Properties.Budget.CostFilters).toEqual({ Service: ["Amazon Bedrock"] });
    expect(budget.Properties.Budget.BudgetLimit.Amount).toBe(1);
    expect(budget.Properties.NotificationsWithSubscribers.map((n: Json) => n.Notification.Threshold)).toEqual([80, 100]);
    expect(checkTemplate(json, rules)).toEqual([]);
  });

  it("5.2 at 100% the budget attaches a deny-InvokeModel policy to the agents' role", () => {
    const actions = all.filter((r) => r.Type === "AWS::Budgets::BudgetsAction");
    expect(actions).toHaveLength(1);
    const a = actions[0]!.Properties;
    expect(a).toMatchObject({
      ActionType: "APPLY_IAM_POLICY",
      ActionThreshold: { Type: "PERCENTAGE", Value: 100 },
      ApprovalModel: "AUTOMATIC",
      NotificationType: "ACTUAL",
      Subscribers: [{ Type: "EMAIL", Address: "owner@example.com" }],
    });
    // The policy it attaches denies model calls, and nothing else.
    const policyId = a.Definition.IamActionDefinition.PolicyArn.Ref as string;
    const policy = json.Resources[policyId]!;
    expect(policy.Type).toBe("AWS::IAM::ManagedPolicy");
    expect(policy.Properties.PolicyDocument.Statement).toEqual([
      { Effect: "Deny", Action: ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"], Resource: "*" },
    ]);
    // It goes on the agents function's role.
    const agentsFn = all.find((r) => r.Type === "AWS::Lambda::Function" && r.Properties.Handler === "scope_agents.lambdas.handler")!;
    const agentsRoleId = agentsFn.Properties.Role["Fn::GetAtt"][0] as string;
    expect(a.Definition.IamActionDefinition.Roles).toEqual([{ Ref: agentsRoleId }]);
    // The role AWS Budgets assumes may only attach or detach that policy on that role.
    const roleId = a.ExecutionRoleArn["Fn::GetAtt"][0] as string;
    expect(json.Resources[roleId]!.Properties.AssumeRolePolicyDocument.Statement[0].Principal).toEqual({ Service: "budgets.amazonaws.com" });
    const grants = all
      .filter((r) => r.Type === "AWS::IAM::Policy" && JSON.stringify(r.Properties.Roles).includes(roleId))
      .flatMap((p) => p.Properties.PolicyDocument.Statement as Json[]);
    expect(grants).toHaveLength(1);
    expect(grants[0]!.Action).toEqual(["iam:AttachRolePolicy", "iam:DetachRolePolicy"]);
    expect(grants[0]!.Condition).toEqual({ ArnEquals: { "iam:PolicyARN": { Ref: policyId } } });
  });
});

describe("Phase 7 Slack", () => {
  it("adds nothing when Slack is not set up", () => {
    const json = JSON.stringify(Template.fromStack(makeStack()).toJSON());
    expect(json).not.toContain("scope_slack");
    expect(json).not.toContain("AWS::SQS::Queue");
  });

  const stack = new ScopeStack(new App({ context: { placeholderCode: "true" } }), "ScopeSlack", {
    env: { account: "111122223333", region: "us-east-2" },
    config: { ...config, slack: { enabled: true, askCapPerDay: 5 } },
  });
  const template = Template.fromStack(stack);
  const json = template.toJSON() as { Resources: Resources };
  const all = Object.values(json.Resources);
  const of = (type: string) => all.filter((r) => r.Type === type);
  const byHandler = (h: string) => of("AWS::Lambda::Function").find((f) => f.Properties.Handler === h)!;

  it("uses approved resource types only", () => {
    expect(checkTemplate(template.toJSON(), rules)).toEqual([]);
  });

  it("7.2 receiver: public URL checked by Slack's signature, queue with a dead-letter queue", () => {
    const urls = of("AWS::Lambda::Url");
    expect(urls.map((u) => u.Properties.AuthType).sort()).toEqual(["AWS_IAM", "NONE"]);
    const receiver = byHandler("scope_slack.receiver_lambda.handler");
    expect(receiver.Properties.ReservedConcurrentExecutions).toBe(1);
    expect(receiver.Properties.Timeout).toBeLessThanOrEqual(5);
    const queues = of("AWS::SQS::Queue");
    expect(queues).toHaveLength(2);
    const main = queues.find((q) => q.Properties.RedrivePolicy)!;
    expect(main.Properties.RedrivePolicy.maxReceiveCount).toBe(3);
    for (const q of queues) expect(q.Properties.SqsManagedSseEnabled).toBe(true);
    template.hasResourceProperties("AWS::Lambda::EventSourceMapping", {
      FunctionResponseTypes: ["ReportBatchItemFailures"],
    });
    expect(JSON.stringify(json)).not.toMatch(/conversations\.(history|replies)/);
  });

  it("7.2 the secret is read from one parameter, never written by the stack", () => {
    const reads = of("AWS::IAM::Policy").flatMap((p) => p.Properties.PolicyDocument.Statement as Json[])
      .filter((st) => JSON.stringify(st.Action).includes("ssm:GetParameter") && JSON.stringify(st.Resource).includes("/slack"));
    // The receiver's role and the worker's (the agents' role), each on exactly that parameter.
    expect(reads).toHaveLength(2);
    for (const st of reads) expect(JSON.stringify(st.Resource)).toMatch(/:parameter\/scope\/lumen-lark-creative\/slack"/);
    expect(of("AWS::SSM::Parameter").map((p) => p.Properties.Name)).not.toContain("/scope/lumen-lark-creative/slack");
  });

  it("7.5 the worker runs on the agents' role, so the model budget stop covers Slack too", () => {
    const worker = byHandler("scope_slack.lambdas.worker_handler");
    const agents = byHandler("scope_agents.lambdas.handler");
    expect(worker.Properties.Role).toEqual(agents.Properties.Role);
    expect(worker.Properties.Environment.Variables.ASK_CAP_PER_DAY).toBe("5");
    expect(worker.Properties.Environment.Variables.MODEL_PROVIDER).toBe("none");
  });

  it("7.4 one schedule per Slack post, in the company's time zone", () => {
    const posts = of("AWS::Scheduler::Schedule").filter((s) => String(s.Properties.Description).startsWith("Scope Slack post"));
    expect(posts).toHaveLength(3);
    for (const s of posts) expect(s.Properties.ScheduleExpressionTimezone).toBe(config.timeZone);
  });

  it("stays inside the concurrency and free alarm limits", () => {
    const fns = of("AWS::Lambda::Function");
    expect(fns.reduce((n, f) => n + f.Properties.ReservedConcurrentExecutions, 0)).toBeLessThanOrEqual(10);
    expect(of("AWS::CloudWatch::Alarm").length).toBeLessThanOrEqual(10);
    expect(of("AWS::Logs::LogGroup").length).toBe(fns.length);
  });
});

describe("5.12 MCP allowlist", () => {
  it("is empty by default, so agents reach no outside MCP server", () => {
    const stack = new ScopeStack(new App({ context: { placeholderCode: "true" } }), "ScopeMcp", {
      env: { account: "111122223333", region: "us-east-2" },
      config,
    });
    const fns = Object.values((Template.fromStack(stack).toJSON() as { Resources: Resources }).Resources);
    const agentsFn = fns.find((r) => r.Type === "AWS::Lambda::Function" && r.Properties.Handler === "scope_agents.lambdas.handler")!;
    expect(agentsFn.Properties.Environment.Variables.MCP_ALLOWLIST).toBe("[]");
  });

  it("takes exact host names only", () => {
    expect(mcpAllowlist(["MCP.HubSpot.com"])).toEqual(["mcp.hubspot.com"]);
    for (const bad of ["https://mcp.hubspot.com", "*.hubspot.com", "mcp.hubspot.com/mcp", "localhost"]) {
      expect(() => mcpAllowlist([bad])).toThrow(/not an exact host name/);
    }
  });
});
