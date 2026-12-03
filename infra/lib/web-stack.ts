import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps, Tags } from "aws-cdk-lib";
import {
  AllowedMethods,
  CachePolicy,
  Distribution,
  HttpVersion,
  PriceClass,
  ResponseHeadersPolicy,
  SecurityPolicyProtocol,
  ViewerProtocolPolicy,
} from "aws-cdk-lib/aws-cloudfront";
import { S3BucketOrigin } from "aws-cdk-lib/aws-cloudfront-origins";
import { BlockPublicAccess, Bucket, BucketEncryption, ObjectOwnership } from "aws-cdk-lib/aws-s3";
import type { Construct } from "constructs";

/**
 * The public demo (build plan 2.5): a private S3 bucket behind CloudFront with origin access
 * control. Nothing here costs money at demo traffic:
 *
 * - The bucket is private; only this distribution can read it (no public bucket policy, no
 *   website hosting).
 * - CloudFront is deployed on pay-as-you-go and then switched by the owner, once, to the
 *   flat-rate **Free plan** in the console (it is chosen in the console, not in CloudFormation;
 *   docs checked 2026-12-02). The Free plan has no overage charges. Runbook: docs/runbooks/web.md.
 * - Price class 100 (North America and Europe edges) keeps any pay-as-you-go traffic cheapest.
 * - Uploads, cache headers, and invalidation are done by the deploy workflow (task 2.6), not by a
 *   CDK BucketDeployment, which would add a Lambda and a custom resource.
 *
 * The app is a single-page app: unknown paths return index.html so `/acme/pipeline` loads.
 */
export class WebStack extends Stack {
  readonly bucket: Bucket;
  readonly distribution: Distribution;

  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);
    Tags.of(this).add("project", "scope");
    Tags.of(this).add("component", "web");

    this.bucket = new Bucket(this, "Site", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      objectOwnership: ObjectOwnership.BUCKET_OWNER_ENFORCED,
      versioned: false,
      // The site is rebuilt from the repository on every deploy; keeping the bucket on stack
      // deletion only leaves orphaned cents of storage, so it goes with the stack. The deploy
      // workflow empties it first (`cdk destroy` fails on a non-empty bucket by design).
      removalPolicy: RemovalPolicy.DESTROY,
      lifecycleRules: [{ abortIncompleteMultipartUploadAfter: Duration.days(1) }],
    });

    this.distribution = new Distribution(this, "Cdn", {
      comment: "Scope public demo",
      defaultRootObject: "index.html",
      defaultBehavior: {
        origin: S3BucketOrigin.withOriginAccessControl(this.bucket),
        viewerProtocolPolicy: ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        allowedMethods: AllowedMethods.ALLOW_GET_HEAD,
        // Compresses responses under 10 MB; the DuckDB engine is uploaded pre-compressed (2.6).
        cachePolicy: CachePolicy.CACHING_OPTIMIZED,
        compress: true,
        // A managed policy (no extra resource): HSTS, nosniff, frame-deny, referrer policy.
        responseHeadersPolicy: ResponseHeadersPolicy.SECURITY_HEADERS,
      },
      errorResponses: [
        // With OAC, S3 answers 403 for a missing key; send the app shell and let the router decide.
        { httpStatus: 403, responseHttpStatus: 200, responsePagePath: "/index.html", ttl: Duration.seconds(0) },
        { httpStatus: 404, responseHttpStatus: 200, responsePagePath: "/index.html", ttl: Duration.seconds(0) },
      ],
      priceClass: PriceClass.PRICE_CLASS_100,
      httpVersion: HttpVersion.HTTP2_AND_3,
      minimumProtocolVersion: SecurityPolicyProtocol.TLS_V1_2_2021,
      enableIpv6: true,
    });

    new CfnOutput(this, "SiteBucket", { value: this.bucket.bucketName });
    new CfnOutput(this, "DistributionId", { value: this.distribution.distributionId });
    new CfnOutput(this, "SiteUrl", { value: `https://${this.distribution.distributionDomainName}` });
  }
}
