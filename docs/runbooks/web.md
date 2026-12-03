# Runbook: the public demo site

Build plan 2.5 and 2.6. Everything here is free at demo traffic: a private S3 bucket (cents) and a CloudFront distribution on the **flat-rate Free plan** ($0, no overage charges).

## Before you start

- Owner tasks 0.1 (Paid-plan account, MFA, spend limit) and 0.2 (budgets) are done. The flat-rate plans are not available to Free-plan accounts.
- On a "Sign up for AWS (new)" account, work in **AWS CloudShell** in the console: it is already signed in, and Regional resources must be in the project's Region (`us-east-2` for US addresses). Do not activate advanced features to get IAM Identity Center: that removes the spend limit for good (design §23, 2026-12-03).
- CDK is bootstrapped in `us-east-2` (task 0.4), once, from CloudShell:

```bash
npx -y aws-cdk@2.1149.0 bootstrap aws://<account-id>/us-east-2
```

  Bootstrap creates a staging bucket, an empty container repository, roles, and a parameter. None of them costs anything while unused **(verify the repository is empty after bootstrap)**.
- In CloudShell, get the code and the CDK tools (the repository is public):

```bash
git clone --depth 1 https://github.com/saltylvn/scope && cd scope
```

```bash
npx -y pnpm@10.28.0 install --filter @scope/infra --frozen-lockfile
```

## 1. Deploy the stack (once, and after infrastructure changes)

```bash
cd infra && npx cdk deploy ScopeWeb --exclusively -c placeholderCode=true
```

The outputs are `SiteBucket`, `DistributionId`, and `SiteUrl` (`https://dxxxx.cloudfront.net`).

## 2. Switch the distribution to the Free plan (once)

The plan is chosen in the CloudFront console, not in CloudFormation (AWS docs, checked 2026-12-02).

1. CloudFront console → the "Scope public demo" distribution.
2. Choose its pricing plan and pick **Free**. Review what the Free plan includes and excludes on that page **(verify that origin access control, custom error responses, and the managed security-headers policy are all included)**.
3. Record the date in `docs/STATUS.md`.

Until this is done the distribution is on pay-as-you-go, which is still inside the always-free 1 TB and 10M requests a month.

**On a "Sign up for AWS (new)" account this step is not available** (checked 2026-12-03): the console asks for IAM permissions that the AWS-managed sign-in role does not have, and adding them needs advanced features, which remove the spend limit. Skip it: the demo stays on pay-as-you-go inside the always-free allowance, with the spend limit and budgets as the backstop.

## 3. Upload the site

From the repository root:

```bash
make web
```

```bash
infra/scripts/upload-site.sh ScopeWeb
```

Create the GitHub deploy role (task 0.6) once, from CloudShell in the repository folder: `infra/scripts/create-deploy-role.sh`. It prints the role's ARN: set it as the repository variable `AWS_DEPLOY_ROLE_ARN`, and the **Deploy demo** workflow does this on every push to `main` and once a day.

The deploy role needs only: `cloudformation:DescribeStacks` on `ScopeWeb`; `s3:ListBucket`, `s3:PutObject`, `s3:DeleteObject` on the site bucket; `cloudfront:CreateInvalidation` and `cloudfront:GetDistribution` on the distribution.

## 4. Check it

- Open `SiteUrl` on an iPhone in Safari, an iPad, and a Mac. Then one Android phone if available. Switch the device between light and dark.
- Open a deep link such as `/lumen-lark-creative/pipeline` directly: it must load (SPA fallback).
- Tap a number: its records open. The first tap loads the in-browser database (about 8 MB).

## Remove it

```bash
aws s3 rm "s3://<SiteBucket>" --recursive
```

```bash
cd infra && pnpm cdk destroy ScopeWeb
```
