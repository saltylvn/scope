// Fails a synthesized CloudFormation template that would deploy anything outside
// infra/approved-services.json, or an approved service configured in a way that costs money.

export interface ApprovedServices {
  approved: Record<string, string>;
  forbidden: Record<string, string>;
}

export interface Problem {
  logicalId: string;
  type: string;
  reason: string;
}

interface Resource {
  Type?: string;
  Properties?: Record<string, unknown>;
}

type PropertyRule = (props: Record<string, unknown>) => string | undefined;

const propertyRules: Record<string, PropertyRule[]> = {
  "AWS::DynamoDB::Table": [
    (p) =>
      p.BillingMode === "PAY_PER_REQUEST"
        ? "on-demand DynamoDB has no free capacity; tables must be provisioned"
        : undefined,
  ],
  "AWS::Lambda::Function": [
    (p) =>
      p.VpcConfig !== undefined
        ? "Lambda in a VPC usually needs a NAT gateway; keep functions out of VPCs"
        : undefined,
  ],
  "AWS::Lambda::Alias": [
    (p) =>
      p.ProvisionedConcurrencyConfig !== undefined
        ? "provisioned concurrency bills by the hour"
        : undefined,
  ],
  "AWS::Lambda::Version": [
    (p) =>
      p.ProvisionedConcurrencyConfig !== undefined
        ? "provisioned concurrency bills by the hour"
        : undefined,
  ],
};

export function checkTemplate(template: unknown, rules: ApprovedServices): Problem[] {
  const resources = ((template as { Resources?: Record<string, Resource> })?.Resources ??
    {}) as Record<string, Resource>;
  const problems: Problem[] = [];

  for (const [logicalId, resource] of Object.entries(resources)) {
    const type = resource.Type ?? "(missing Type)";
    const forbidden = rules.forbidden[type];
    if (forbidden !== undefined) {
      problems.push({ logicalId, type, reason: `forbidden: ${forbidden}` });
      continue;
    }
    if (rules.approved[type] === undefined) {
      problems.push({ logicalId, type, reason: "not on the approved list" });
      continue;
    }
    for (const rule of propertyRules[type] ?? []) {
      const reason = rule(resource.Properties ?? {});
      if (reason !== undefined) problems.push({ logicalId, type, reason });
    }
  }
  return problems;
}
