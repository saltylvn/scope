import { readFileSync } from "node:fs";
import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { checkTemplate, type ApprovedServices } from "../lib/approved-services.js";
import { WebStack } from "../lib/web-stack.js";

const rules = JSON.parse(
  readFileSync(new URL("../approved-services.json", import.meta.url), "utf8"),
) as ApprovedServices;

const template = () => Template.fromStack(new WebStack(new App(), "ScopeWeb", { env: { region: "us-west-2" } }));

describe("WebStack", () => {
  it("uses only approved resources", () => {
    expect(checkTemplate(template().toJSON(), rules)).toEqual([]);
  });

  it("keeps the bucket private: all public access blocked, TLS only, no website hosting", () => {
    const t = template();
    t.hasResourceProperties("AWS::S3::Bucket", {
      PublicAccessBlockConfiguration: {
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      },
      WebsiteConfiguration: Match.absent(),
    });
    const policy = JSON.stringify(t.findResources("AWS::S3::BucketPolicy"));
    expect(policy).toContain("aws:SecureTransport");
    expect(policy).toContain("cloudfront.amazonaws.com");
    expect(policy).not.toMatch(/"Principal":\s*"\*"[^}]*"Effect":\s*"Allow"/);
  });

  it("serves the app over HTTPS through origin access control, with SPA fallback", () => {
    const t = template();
    t.resourceCountIs("AWS::CloudFront::OriginAccessControl", 1);
    t.hasResourceProperties("AWS::CloudFront::Distribution", {
      DistributionConfig: Match.objectLike({
        DefaultRootObject: "index.html",
        PriceClass: "PriceClass_100",
        DefaultCacheBehavior: Match.objectLike({ ViewerProtocolPolicy: "redirect-to-https", Compress: true }),
        CustomErrorResponses: [
          Match.objectLike({ ErrorCode: 403, ResponseCode: 200, ResponsePagePath: "/index.html" }),
          Match.objectLike({ ErrorCode: 404, ResponseCode: 200, ResponsePagePath: "/index.html" }),
        ],
      }),
    });
  });

  it("adds no Lambda or custom resource (uploads happen in the deploy workflow)", () => {
    const t = template().toJSON() as { Resources: Record<string, { Type: string }> };
    const types = Object.values(t.Resources).map((r) => r.Type);
    expect(types.some((x) => x.startsWith("AWS::Lambda") || x.startsWith("Custom::"))).toBe(false);
  });
});
