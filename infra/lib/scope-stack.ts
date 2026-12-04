import { readFileSync } from "node:fs";
import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps, Tags, TimeZone } from "aws-cdk-lib";
import {
  AccessLevel,
  AllowedMethods,
  CachePolicy,
  Distribution,
  HttpVersion,
  OriginRequestPolicy,
  PriceClass,
  ResponseHeadersPolicy,
  SecurityPolicyProtocol,
  ViewerProtocolPolicy,
} from "aws-cdk-lib/aws-cloudfront";
import { FunctionUrlOrigin, S3BucketOrigin } from "aws-cdk-lib/aws-cloudfront-origins";
import { Alarm, ComparisonOperator, TreatMissingData } from "aws-cdk-lib/aws-cloudwatch";
import { SnsAction } from "aws-cdk-lib/aws-cloudwatch-actions";
import {
  AccountRecovery,
  FeaturePlan,
  ManagedLoginVersion,
  OAuthScope,
  UserPool,
  UserPoolClient,
  UserPoolGroup,
} from "aws-cdk-lib/aws-cognito";
import { AttributeType, BillingMode, Table, TableEncryption } from "aws-cdk-lib/aws-dynamodb";
import {
  Architecture,
  Function as LambdaFunction,
  FunctionUrlAuthType,
  Runtime,
} from "aws-cdk-lib/aws-lambda";
import { Effect, ManagedPolicy, PolicyStatement, Role, ServicePrincipal } from "aws-cdk-lib/aws-iam";
import { LogGroup, RetentionDays } from "aws-cdk-lib/aws-logs";
import { StringParameter } from "aws-cdk-lib/aws-ssm";
import { SqsEventSource } from "aws-cdk-lib/aws-lambda-event-sources";
import { Queue, QueueEncryption } from "aws-cdk-lib/aws-sqs";
import { ContextAttribute, Schedule, ScheduleExpression, ScheduleTargetInput } from "aws-cdk-lib/aws-scheduler";
import { LambdaInvoke as ScheduleLambda, StepFunctionsStartExecution } from "aws-cdk-lib/aws-scheduler-targets";
import { CfnBudget, CfnBudgetsAction } from "aws-cdk-lib/aws-budgets";
import {
  BlockPublicAccess,
  Bucket,
  BucketEncryption,
  HttpMethods,
  ObjectOwnership,
} from "aws-cdk-lib/aws-s3";
import { Topic } from "aws-cdk-lib/aws-sns";
import { EmailSubscription } from "aws-cdk-lib/aws-sns-subscriptions";
import {
  DefinitionBody,
  StateMachine,
  StateMachineType,
  TaskInput,
} from "aws-cdk-lib/aws-stepfunctions";
import { LambdaInvoke } from "aws-cdk-lib/aws-stepfunctions-tasks";
import type { Construct } from "constructs";
import { lambdaCode } from "./lambda-code.js";

/** One client deployment's settings: infra/config/<name>.json. */
export interface DeploymentConfig {
  orgId: string;
  companyName: string;
  connectors: unknown[];
  nightlySchedule: string;
  scheduleTimeZone: string;
  authDomainPrefix: string;
  /** The company's IANA time zone: business hours and weekly reviews use it (Phase 4). */
  timeZone: string;
  alarmEmail?: string;
  /**
   * Agents (Phase 5). `modelProvider: "none"` (the default) runs every agent on its rules: no
   * Bedrock permission, no model spend. `"bedrock"` grants InvokeModel on the approved model
   * ARNs only and adds a Bedrock-only AWS Budget that emails `alarmEmail`.
   */
  agents?: {
    modelProvider: "none" | "bedrock";
    monthlyBudgetUsd: number;
    /** Exact host names of outside MCP servers agents may call (5.12). Empty or absent: none. */
    mcpAllowlist?: string[];
  };
  /**
   * Slack (Phase 7). Absent or `enabled: false`: no Slack resources at all. When enabled, the
   * owner first stores the app's signing secret and bot token in a SecureString parameter
   * (`/scope/<orgId>/slack`, runbook docs/runbooks/slack.md); CloudFormation never sees them.
   */
  slack?: {
    enabled: boolean;
    /** Model-answered Slack questions per day (design 9.5 layer 4); reviewed questions are free. */
    askCapPerDay?: number;
  };
}

export interface ScopeStackProps extends StackProps {
  config: DeploymentConfig;
}

interface TableSchema {
  partitionKey: string;
  sortKey: string;
  ttlAttribute: string;
  readCapacity: number;
  writeCapacity: number;
  index: { name: string; partitionKey: string; sortKey: string; readCapacity: number; writeCapacity: number };
}

interface ApprovedModels {
  region: string;
  models: Record<string, { foundation_model: string }>;
}
const APPROVED_MODELS = JSON.parse(
  readFileSync(new URL("../../services/agents/scope_agents/approved_models.json", import.meta.url), "utf8"),
) as ApprovedModels;
const AGENT_SCHEDULES = (
  JSON.parse(readFileSync(new URL("../../services/agents/schedules.json", import.meta.url), "utf8")) as {
    schedules: { agent: string; cron: string }[];
  }
).schedules;
/** Regions a `us.` geo inference profile may route a request to. */
const US_PROFILE_REGIONS = ["us-east-1", "us-east-2", "us-west-2"];

/**
 * The ARNs agents may invoke (design 9.5, layer 1): each approved `us.` inference profile in
 * this account and Region, and the foundation model behind it in the Regions the profile routes
 * to. Nothing else, so a configuration mistake cannot reach an expensive model.
 */
/** The MCP allowlist as exact, lower-case host names; anything else stops the synth. */
export function mcpAllowlist(hosts: string[] = []): string[] {
  for (const h of hosts) {
    if (!/^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$/i.test(h)) {
      throw new Error(`mcpAllowlist: ${JSON.stringify(h)} is not an exact host name (no scheme, path or wildcard)`);
    }
  }
  return hosts.map((h) => h.toLowerCase());
}

export function bedrockModelArns(account: string, region: string): string[] {
  const out: string[] = [];
  for (const [profile, m] of Object.entries(APPROVED_MODELS.models)) {
    out.push(`arn:aws:bedrock:${region}:${account}:inference-profile/${profile}`);
    for (const r of US_PROFILE_REGIONS) out.push(`arn:aws:bedrock:${r}::foundation-model/${m.foundation_model}`);
  }
  return out;
}

const DOW = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];
/** A five-field Unix cron as an EventBridge Scheduler `cron()` (six fields, named weekdays). */
export function schedulerCron(cron: string): string {
  const parts = cron.trim().split(/\s+/);
  if (parts.length !== 5) throw new Error(`expected a five-field cron, got ${cron}`);
  const [min, hour, dom, month, dow] = parts as [string, string, string, string, string];
  if (dow === "*") return `cron(${min} ${hour} ${dom} ${month} ? *)`;
  const named = dow.replace(/\d/g, (d) => DOW[Number(d)] ?? d);
  return `cron(${min} ${hour} ? ${month} ${named} *)`;
}

const SCHEMA = JSON.parse(
  readFileSync(new URL("../../services/common/scope_common/table_schema.json", import.meta.url), "utf8"),
) as TableSchema;

/** Reserved concurrency per function: the cost blast shield (design 17, 18). Sums to 10. */
const CONCURRENCY = {
  sync: 1,
  transform: 1,
  metrics: 1,
  notify: 1,
  api: 5,
  agents: 1,
  slackReceiver: 1,
  slackWorker: 1,
} as const;
/** With Slack on, the API gives up two of its five so the total stays at 10 (open question 4). */
const API_CONCURRENCY_WITH_SLACK = 3;
const SLACK_SCHEDULES = (
  JSON.parse(
    readFileSync(new URL("../../services/slack/scope_slack/schedules.json", import.meta.url), "utf8"),
  ) as { schedules: { post: string; cron: string }[] }
).schedules;

/**
 * Scope's backend for one client (build plan Phase 3). Every resource type here is on the
 * approved list and inside an always-free allowance at one small client's volume (design 18):
 *
 * - **Data lake** (3.1): a private S3 bucket. `raw/` expires after 90 days.
 * - **Operational table** (3.2): DynamoDB, provisioned at fixed capacity from table_schema.json.
 * - **Pipeline** (3.3-3.5): four Python functions (sync, transform, metrics, notify) run in order
 *   by a Standard Step Functions workflow, started nightly by EventBridge Scheduler.
 * - **Sign-in** (3.6): a Cognito user pool (Essentials) with the classic hosted sign-in page and
 *   three groups that are the roles: owner, lead, member.
 * - **API** (3.7): a function URL that only CloudFront can call (origin access control); the
 *   function checks the person's token itself.
 * - **App** (3.8): the React app from a private bucket on the same CloudFront distribution, so
 *   the app and `/api/*` share an origin and need no CORS.
 * - **Guardrails** (3.9): reserved concurrency, 14-day logs, and an error alarm on every function
 *   and on the workflow, all sent to one SNS topic.
 */
export class ScopeStack extends Stack {
  constructor(scope: Construct, id: string, props: ScopeStackProps) {
    super(scope, id, props);
    const { config } = props;
    Tags.of(this).add("project", "scope");
    Tags.of(this).add("component", "backend");
    Tags.of(this).add("org", config.orgId);

    // ------------------------------------------------------------------ 3.1 data lake
    const data = new Bucket(this, "Data", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      objectOwnership: ObjectOwnership.BUCKET_OWNER_ENFORCED,
      versioned: false,
      // A client's data: kept if the stack is deleted, removed on purpose (runbook).
      removalPolicy: RemovalPolicy.RETAIN,
      lifecycleRules: [
        { id: "raw-90-days", prefix: "raw/", expiration: Duration.days(90) },
        { id: "abort-uploads", abortIncompleteMultipartUploadAfter: Duration.days(1) },
      ],
      // Pre-signed links to the marts are fetched by the browser. The link itself is the
      // credential (signed, 5 minutes); only GET is allowed and no cookies are involved.
      cors: [{ allowedMethods: [HttpMethods.GET], allowedOrigins: ["*"], maxAge: 3000 }],
    });

    // ------------------------------------------------------------------ 3.2 operational table
    const table = new Table(this, "Ops", {
      partitionKey: { name: SCHEMA.partitionKey, type: AttributeType.STRING },
      sortKey: { name: SCHEMA.sortKey, type: AttributeType.STRING },
      billingMode: BillingMode.PROVISIONED,
      readCapacity: SCHEMA.readCapacity,
      writeCapacity: SCHEMA.writeCapacity,
      encryption: TableEncryption.AWS_MANAGED,
      timeToLiveAttribute: SCHEMA.ttlAttribute,
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: false },
      removalPolicy: RemovalPolicy.RETAIN,
    });
    table.addGlobalSecondaryIndex({
      indexName: SCHEMA.index.name,
      partitionKey: { name: SCHEMA.index.partitionKey, type: AttributeType.STRING },
      sortKey: { name: SCHEMA.index.sortKey, type: AttributeType.STRING },
      readCapacity: SCHEMA.index.readCapacity,
      writeCapacity: SCHEMA.index.writeCapacity,
    });

    // ------------------------------------------------------------------ alarms go here
    const alerts = new Topic(this, "Alerts", { displayName: "Scope alerts" });
    if (config.alarmEmail) alerts.addSubscription(new EmailSubscription(config.alarmEmail));

    // ------------------------------------------------------------------ functions (3.9 guardrails)
    const functions: LambdaFunction[] = [];
    const fn = (
      name: keyof typeof CONCURRENCY,
      bundle: "pipeline" | "api" | "agents" | "slack",
      handler: string,
      opts: { memoryMb: number; timeout: Duration; env: Record<string, string>; role?: Role; concurrency?: number },
    ) => {
      const logGroup = new LogGroup(this, `${name}Logs`, {
        retention: RetentionDays.TWO_WEEKS,
        removalPolicy: RemovalPolicy.DESTROY,
      });
      const f = new LambdaFunction(this, `${name}Fn`, {
        description: `Scope ${name}`,
        runtime: Runtime.PYTHON_3_13,
        architecture: Architecture.ARM_64,
        code: lambdaCode(this, bundle),
        handler,
        memorySize: opts.memoryMb,
        timeout: opts.timeout,
        reservedConcurrentExecutions: opts.concurrency ?? CONCURRENCY[name],
        role: opts.role,
        logGroup,
        environment: opts.env,
      });
      functions.push(f);
      new Alarm(this, `${name}Errors`, {
        alarmDescription: `Scope ${name} function failed`,
        metric: f.metricErrors({ period: Duration.minutes(5) }),
        threshold: 1,
        evaluationPeriods: 1,
        comparisonOperator: ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        treatMissingData: TreatMissingData.NOT_BREACHING,
      }).addAlarmAction(new SnsAction(alerts));
      return f;
    };

    const pipelineEnv = {
      ORG_ID: config.orgId,
      COMPANY_NAME: config.companyName,
      DATA_BUCKET: data.bucketName,
      TABLE_NAME: table.tableName,
      CONNECTORS: JSON.stringify(config.connectors),
      TIME_ZONE: config.timeZone,
      SCOPE_DATA_DIR: "/var/task/data",
      WORK_DIR: "/tmp/scope",
    };
    const sync = fn("sync", "pipeline", "scope_pipeline.lambdas.sync_handler", {
      memoryMb: 512,
      timeout: Duration.minutes(5),
      env: pipelineEnv,
    });
    const transform = fn("transform", "pipeline", "scope_pipeline.lambdas.transform_handler", {
      memoryMb: 1024,
      timeout: Duration.minutes(5),
      env: pipelineEnv,
    });
    const metrics = fn("metrics", "pipeline", "scope_pipeline.lambdas.metrics_handler", {
      memoryMb: 1024,
      timeout: Duration.minutes(2),
      env: pipelineEnv,
    });
    const notify = fn("notify", "pipeline", "scope_pipeline.lambdas.notify_handler", {
      memoryMb: 256,
      timeout: Duration.seconds(30),
      env: { ...pipelineEnv, TOPIC_ARN: alerts.topicArn },
    });

    // Least privilege: each function gets only what it uses.
    data.grantReadWrite(sync, "raw/*");
    data.grantRead(transform, "raw/*");
    data.grantPut(transform, "curated/*");
    data.grantPut(transform, "marts/*");
    data.grantRead(metrics, "marts/*");
    data.grantPut(metrics, "app/*");
    for (const f of [sync, transform, metrics, notify]) table.grantReadWriteData(f);
    alerts.grantPublish(notify);

    // ------------------------------------------------------------------ 3.5 nightly workflow
    const step = (id: string, f: LambdaFunction, payload: TaskInput) =>
      new LambdaInvoke(this, id, {
        lambdaFunction: f,
        payload,
        payloadResponseOnly: true,
        retryOnServiceExceptions: true,
        resultPath: `$.results.${id}`,
      });
    // Input: {"today": "<ISO time>"}. Each step's summary is kept under $.results so the last
    // step can report all of them.
    const today = TaskInput.fromObject({ "today.$": "$.today" });
    const definition = step("Sync", sync, today)
      .addRetry({ errors: ["States.TaskFailed"], maxAttempts: 2, interval: Duration.seconds(30), backoffRate: 2 })
      .next(step("Transform", transform, today))
      .next(step("Metrics", metrics, today))
      .next(
        step(
          "Notify",
          notify,
          TaskInput.fromObject({
            "results.$": "States.Array($.results.Sync, $.results.Transform, $.results.Metrics)",
          }),
        ),
      );
    const workflow = new StateMachine(this, "Nightly", {
      stateMachineType: StateMachineType.STANDARD,
      definitionBody: DefinitionBody.fromChainable(definition),
      timeout: Duration.minutes(30),
    });
    new Alarm(this, "WorkflowFailed", {
      alarmDescription: "Scope nightly workflow failed",
      metric: workflow.metricFailed({ period: Duration.minutes(5) }),
      threshold: 1,
      evaluationPeriods: 1,
      treatMissingData: TreatMissingData.NOT_BREACHING,
    }).addAlarmAction(new SnsAction(alerts));

    new Schedule(this, "NightlySchedule", {
      description: "Scope nightly pipeline",
      schedule: ScheduleExpression.expression(config.nightlySchedule, TimeZone.of(config.scheduleTimeZone)),
      target: new StepFunctionsStartExecution(workflow, {
        input: ScheduleTargetInput.fromObject({ today: ContextAttribute.scheduledTime }),
        retryAttempts: 2,
      }),
    });

    // ------------------------------------------------------------------ Phase 5 agents
    const agentsConfig = config.agents ?? { modelProvider: "none", monthlyBudgetUsd: 1 };
    const agents = fn("agents", "agents", "scope_agents.lambdas.handler", {
      memoryMb: 1024,
      timeout: Duration.minutes(5),
      env: {
        ...pipelineEnv,
        TOPIC_ARN: alerts.topicArn,
        MODEL_PROVIDER: agentsConfig.modelProvider,
        MONTHLY_BUDGET_USD: String(agentsConfig.monthlyBudgetUsd),
        MCP_ALLOWLIST: JSON.stringify(mcpAllowlist(agentsConfig.mcpAllowlist)),
      },
    });
    data.grantRead(agents, "marts/*");
    table.grantReadWriteData(agents);
    alerts.grantPublish(agents);
    if (agentsConfig.modelProvider === "bedrock") {
      agents.addToRolePolicy(
        new PolicyStatement({
          actions: ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
          resources: bedrockModelArns(this.account, this.region),
        }),
      );
      // Layer 5 (design 9.5): a Bedrock-only budget that emails the owner at 80% and 100%, and at
      // 100% attaches a deny-InvokeModel policy to the agents' role (owner-approved 2026-12-03).
      // The first two action-enabled budgets are free (AWS Budgets pricing, checked 2026-12-03).
      // AWS does not undo the action by itself: the owner reverses it in the Budgets console once
      // the month resets, and until then the agents run on their rules.
      if (config.alarmEmail) {
        const budget = new CfnBudget(this, "BedrockBudget", {
          budget: {
            budgetName: `scope-bedrock-${config.orgId}`,
            budgetType: "COST",
            timeUnit: "MONTHLY",
            budgetLimit: { amount: agentsConfig.monthlyBudgetUsd, unit: "USD" },
            costFilters: { Service: ["Amazon Bedrock"] },
          },
          notificationsWithSubscribers: [80, 100].map((threshold) => ({
            notification: {
              notificationType: "ACTUAL",
              comparisonOperator: "GREATER_THAN",
              threshold,
              thresholdType: "PERCENTAGE",
            },
            subscribers: [{ subscriptionType: "EMAIL", address: config.alarmEmail as string }],
          })),
        });
        const denyModels = new ManagedPolicy(this, "BedrockStop", {
          description: "Attached by the Bedrock budget at 100%: stops every model call by the agents.",
          statements: [
            new PolicyStatement({
              effect: Effect.DENY,
              actions: ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
              resources: ["*"],
            }),
          ],
        });
        const agentsRole = agents.role as Role;
        // The role AWS Budgets assumes to run the action: it may attach or detach that one policy
        // on the agents' role, nothing else.
        const actionRole = new Role(this, "BedrockStopRole", {
          assumedBy: new ServicePrincipal("budgets.amazonaws.com"),
          description: "Lets AWS Budgets attach the Bedrock stop policy to the agents' role.",
        });
        actionRole.addToPolicy(
          new PolicyStatement({
            actions: ["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
            resources: [agentsRole.roleArn],
            conditions: { ArnEquals: { "iam:PolicyARN": denyModels.managedPolicyArn } },
          }),
        );
        const stop = new CfnBudgetsAction(this, "BedrockStopAction", {
          budgetName: budget.ref,
          actionType: "APPLY_IAM_POLICY",
          actionThreshold: { type: "PERCENTAGE", value: 100 },
          approvalModel: "AUTOMATIC",
          notificationType: "ACTUAL",
          executionRoleArn: actionRole.roleArn,
          definition: { iamActionDefinition: { policyArn: denyModels.managedPolicyArn, roles: [agentsRole.roleName] } },
          subscribers: [{ type: "EMAIL", address: config.alarmEmail }],
        });
        stop.node.addDependency(actionRole);
      }
    }
    for (const s of AGENT_SCHEDULES) {
      const id = s.agent.replace(/(^|_)([a-z])/g, (_m, _u, c: string) => c.toUpperCase());
      new Schedule(this, `Agent${id}Schedule`, {
        description: `Scope agent ${s.agent}`,
        schedule: ScheduleExpression.expression(schedulerCron(s.cron), TimeZone.of(config.timeZone)),
        target: new ScheduleLambda(agents, {
          input: ScheduleTargetInput.fromObject({ agent: s.agent }),
          retryAttempts: 0,
        }),
      });
    }

    // ------------------------------------------------------------------ Phase 7 Slack
    // Receiver (7.2): a public function URL, because Slack cannot sign AWS requests; Slack's own
    // request signature is the check (scope_slack/signature.py), and reserved concurrency of 1
    // caps what anyone else can make it cost. It only queues. The worker runs on the agents'
    // role, so the Bedrock grant and the budget's deny-at-100% stop cover Slack answers too.
    let slackUrl: string | undefined;
    if (config.slack?.enabled) {
      const secretParam = `/scope/${config.orgId}/slack`;
      const secretArn = this.formatArn({ service: "ssm", resource: "parameter", resourceName: secretParam.slice(1) });
      const dead = new Queue(this, "SlackDeadLetters", {
        retentionPeriod: Duration.days(14),
        encryption: QueueEncryption.SQS_MANAGED,
      });
      const queue = new Queue(this, "SlackEvents", {
        visibilityTimeout: Duration.minutes(6), // six times the worker's timeout
        retentionPeriod: Duration.days(1),
        encryption: QueueEncryption.SQS_MANAGED,
        deadLetterQueue: { queue: dead, maxReceiveCount: 3 },
      });
      const receiver = fn("slackReceiver", "slack", "scope_slack.receiver_lambda.handler", {
        memoryMb: 256,
        timeout: Duration.seconds(5),
        env: { SLACK_SECRET_PARAM: secretParam, QUEUE_URL: queue.queueUrl },
      });
      queue.grantSendMessages(receiver);
      const worker = fn("slackWorker", "agents", "scope_slack.lambdas.worker_handler", {
        memoryMb: 1024,
        timeout: Duration.minutes(1),
        role: agents.role as Role,
        env: {
          ...pipelineEnv,
          MODEL_PROVIDER: agentsConfig.modelProvider,
          MONTHLY_BUDGET_USD: String(agentsConfig.monthlyBudgetUsd),
          ASK_CAP_PER_DAY: String(config.slack.askCapPerDay ?? 0),
          SLACK_SECRET_PARAM: secretParam,
        },
      });
      worker.addEventSource(new SqsEventSource(queue, { batchSize: 5, reportBatchItemFailures: true }));
      for (const f of [receiver, worker]) {
        f.addToRolePolicy(new PolicyStatement({ actions: ["ssm:GetParameter"], resources: [secretArn] }));
      }
      new Alarm(this, "SlackDeadLettersAlarm", {
        alarmDescription: "Slack events failed three times and were set aside",
        metric: dead.metricApproximateNumberOfMessagesVisible({ period: Duration.minutes(5) }),
        threshold: 1,
        evaluationPeriods: 1,
        comparisonOperator: ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        treatMissingData: TreatMissingData.NOT_BREACHING,
      }).addAlarmAction(new SnsAction(alerts));
      for (const s of SLACK_SCHEDULES) {
        const id = s.post.charAt(0).toUpperCase() + s.post.slice(1);
        new Schedule(this, `Slack${id}Schedule`, {
          description: `Scope Slack post ${s.post}`,
          schedule: ScheduleExpression.expression(schedulerCron(s.cron), TimeZone.of(config.timeZone)),
          target: new ScheduleLambda(worker, {
            input: ScheduleTargetInput.fromObject({ scheduled: s.post }),
            retryAttempts: 0,
          }),
        });
      }
      slackUrl = receiver.addFunctionUrl({ authType: FunctionUrlAuthType.NONE }).url;
    }

    // ------------------------------------------------------------------ 3.6 sign-in
    const pool = new UserPool(this, "Users", {
      featurePlan: FeaturePlan.ESSENTIALS,
      selfSignUpEnabled: false, // the owner invites people
      signInAliases: { email: true },
      accountRecovery: AccountRecovery.EMAIL_ONLY,
      passwordPolicy: { minLength: 12 },
      removalPolicy: RemovalPolicy.RETAIN,
    });
    for (const role of ["owner", "lead", "member"]) {
      new UserPoolGroup(this, `${role}Group`, { userPool: pool, groupName: role, description: `Scope ${role}` });
    }
    const domain = pool.addDomain("SignIn", {
      cognitoDomain: { domainPrefix: config.authDomainPrefix },
      // The classic hosted page needs no branding resource; managed login v2 would add one.
      managedLoginVersion: ManagedLoginVersion.CLASSIC_HOSTED_UI,
    });

    // ------------------------------------------------------------------ 3.7 API + 3.8 app
    const site = new Bucket(this, "AppSite", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      objectOwnership: ObjectOwnership.BUCKET_OWNER_ENFORCED,
      removalPolicy: RemovalPolicy.DESTROY,
      lifecycleRules: [{ abortIncompleteMultipartUploadAfter: Duration.days(1) }],
    });

    const clientIdParameter = `/scope/${config.orgId}/app-client-id`;
    const api = fn("api", "api", "scope_api.app.handler", {
      memoryMb: 256,
      timeout: Duration.seconds(10),
      concurrency: config.slack?.enabled ? API_CONCURRENCY_WITH_SLACK : undefined,
      env: {
        ORG_ID: config.orgId,
        DATA_BUCKET: data.bucketName,
        TABLE_NAME: table.tableName,
        USER_POOL_ID: pool.userPoolId,
        AUTH_DOMAIN: `${config.authDomainPrefix}.auth.${this.region}.amazoncognito.com`,
        CLIENT_ID_PARAMETER: clientIdParameter,
        TIME_ZONE: config.timeZone,
      },
    });
    api.addToRolePolicy(
      new PolicyStatement({
        actions: ["ssm:GetParameter"],
        resources: [this.formatArn({ service: "ssm", resource: "parameter", resourceName: clientIdParameter.slice(1) })],
      }),
    );
    data.grantRead(api, "app/*");
    data.grantRead(api, "marts/*");
    // Reads, plus the two writes from Settings (goals and settings, task 4.1), each audited.
    table.grantReadWriteData(api);
    const apiUrl = api.addFunctionUrl({ authType: FunctionUrlAuthType.AWS_IAM });

    const distribution = new Distribution(this, "AppCdn", {
      comment: `Scope for ${config.companyName}`,
      defaultRootObject: "index.html",
      defaultBehavior: {
        // LIST lets S3 answer 404 (not 403) for a path that is not a file, so only 404 needs the
        // app fallback below and the API's own 403s reach the browser unchanged.
        origin: S3BucketOrigin.withOriginAccessControl(site, { originAccessLevels: [AccessLevel.READ, AccessLevel.LIST] }),
        viewerProtocolPolicy: ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        allowedMethods: AllowedMethods.ALLOW_GET_HEAD,
        cachePolicy: CachePolicy.CACHING_OPTIMIZED,
        compress: true,
        responseHeadersPolicy: ResponseHeadersPolicy.SECURITY_HEADERS,
      },
      additionalBehaviors: {
        "/api/*": {
          origin: FunctionUrlOrigin.withOriginAccessControl(apiUrl),
          viewerProtocolPolicy: ViewerProtocolPolicy.HTTPS_ONLY,
          // PUT for Settings (4.1). The browser sends the body's SHA-256 in x-amz-content-sha256,
          // which origin access control needs to sign a body for a function URL.
          allowedMethods: AllowedMethods.ALLOW_ALL,
          cachePolicy: CachePolicy.CACHING_DISABLED,
          // Passes the X-Scope-Token header; CloudFront signs with its own Authorization header.
          originRequestPolicy: OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
          responseHeadersPolicy: ResponseHeadersPolicy.SECURITY_HEADERS,
        },
      },
      // Error pages apply to every path, /api/* included. Only 404 is turned into the app (a
      // deep link such as /lumen/pipeline); the API therefore never answers 404 to the app: it
      // answers 503 when the pipeline has not run yet, and 403 for a role that is not allowed.
      errorResponses: [
        { httpStatus: 404, responseHttpStatus: 200, responsePagePath: "/index.html", ttl: Duration.seconds(0) },
      ],
      priceClass: PriceClass.PRICE_CLASS_100,
      httpVersion: HttpVersion.HTTP2_AND_3,
      minimumProtocolVersion: SecurityPolicyProtocol.TLS_V1_2_2021,
      enableIpv6: true,
    });
    const appUrl = `https://${distribution.distributionDomainName}`;

    const client = new UserPoolClient(this, "AppClient", {
      userPool: pool,
      generateSecret: false, // a browser app: authorization code with PKCE
      authFlows: { userSrp: true },
      oAuth: {
        flows: { authorizationCodeGrant: true },
        scopes: [OAuthScope.OPENID, OAuthScope.EMAIL, OAuthScope.PROFILE],
        callbackUrls: [`${appUrl}/auth/callback`, "http://localhost:5173/auth/callback"],
        logoutUrls: [`${appUrl}/`, "http://localhost:5173/"],
      },
      accessTokenValidity: Duration.hours(1),
      idTokenValidity: Duration.hours(1),
      refreshTokenValidity: Duration.days(30),
      preventUserExistenceErrors: true,
    });
    // Stored where the API reads it at start-up: passing it as an environment variable would make
    // the API depend on the client, which depends on the distribution, which depends on the API.
    new StringParameter(this, "AppClientId", {
      parameterName: clientIdParameter,
      stringValue: client.userPoolClientId,
      description: "Scope app's Cognito client id, read by the API",
    });

    new CfnOutput(this, "DataBucket", { value: data.bucketName });
    new CfnOutput(this, "OpsTable", { value: table.tableName });
    new CfnOutput(this, "Workflow", { value: workflow.stateMachineArn });
    new CfnOutput(this, "UserPoolId", { value: pool.userPoolId });
    new CfnOutput(this, "SignInDomain", { value: domain.domainName });
    new CfnOutput(this, "SiteBucket", { value: site.bucketName });
    new CfnOutput(this, "DistributionId", { value: distribution.distributionId });
    new CfnOutput(this, "SiteUrl", { value: appUrl });
    new CfnOutput(this, "AlertsTopic", { value: alerts.topicArn });
    if (slackUrl) new CfnOutput(this, "SlackReceiverUrl", { value: slackUrl });
  }
}
