import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";

const approved = JSON.parse(
  readFileSync(new URL("../approved-services.json", import.meta.url), "utf8"),
) as ApprovedServices;

const template = (resources: Record<string, unknown>) => ({ Resources: resources });

describe("approved-services check", () => {
  it("passes an empty template", () => {
    expect(checkTemplate({}, approved)).toEqual([]);
  });

  it("passes approved resource types", () => {
    const t = template({
      Fn: { Type: "AWS::Lambda::Function", Properties: {} },
      Bucket: { Type: "AWS::S3::Bucket", Properties: {} },
      Meta: { Type: "AWS::CDK::Metadata", Properties: {} },
    });
    expect(checkTemplate(t, approved)).toEqual([]);
  });

  it("fails a NAT gateway", () => {
    const t = template({ Nat: { Type: "AWS::EC2::NatGateway", Properties: {} } });
    const problems = checkTemplate(t, approved);
    expect(problems).toHaveLength(1);
    expect(problems[0]).toMatchObject({ logicalId: "Nat", type: "AWS::EC2::NatGateway" });
    expect(problems[0]?.reason).toMatch(/NAT/);
  });

  it.each([
    "AWS::EC2::Instance",
    "AWS::SecretsManager::Secret",
    "AWS::KMS::Key",
    "AWS::ApiGateway::RestApi",
    "AWS::ApiGatewayV2::Api",
    "AWS::ECS::Service",
  ])("fails forbidden type %s", (type) => {
    const t = template({ R: { Type: type, Properties: {} } });
    expect(checkTemplate(t, approved)).toHaveLength(1);
  });

  it("fails any type not on the approved list", () => {
    const t = template({ R: { Type: "AWS::RDS::DBInstance", Properties: {} } });
    expect(checkTemplate(t, approved)[0]?.reason).toMatch(/not on the approved list/);
  });

  it("fails an on-demand DynamoDB table", () => {
    const t = template({
      T: { Type: "AWS::DynamoDB::Table", Properties: { BillingMode: "PAY_PER_REQUEST" } },
    });
    expect(checkTemplate(t, approved)[0]?.reason).toMatch(/provisioned/i);
  });

  it("passes a provisioned DynamoDB table", () => {
    const t = template({
      T: { Type: "AWS::DynamoDB::Table", Properties: { BillingMode: "PROVISIONED" } },
    });
    expect(checkTemplate(t, approved)).toEqual([]);
  });

  it("fails a Lambda function in a VPC", () => {
    const t = template({
      F: { Type: "AWS::Lambda::Function", Properties: { VpcConfig: { SubnetIds: ["s"] } } },
    });
    expect(checkTemplate(t, approved)[0]?.reason).toMatch(/VPC/);
  });

  it("fails provisioned concurrency on an alias", () => {
    const t = template({
      A: {
        Type: "AWS::Lambda::Alias",
        Properties: { ProvisionedConcurrencyConfig: { ProvisionedConcurrentExecutions: 1 } },
      },
    });
    expect(checkTemplate(t, approved)[0]?.reason).toMatch(/provisioned concurrency/i);
  });
});
