#!/usr/bin/env bash
# Create the GitHub Actions deploy role for the public demo (build plan 0.6). Run once by the owner,
# from AWS CloudShell or any signed-in shell, after `cdk deploy ScopeWeb`. Safe to run again.
#
#   infra/scripts/create-deploy-role.sh [owner/repo] [stack-name]
#
# It creates (or updates):
#   - the GitHub OIDC identity provider, so GitHub can ask AWS for short-lived credentials;
#   - the role `scope-github-deploy`, which only the `demo` environment of this repository's
#     workflows can assume (matched on GitHub's numeric repository IDs); and
#   - an inline policy with exactly what infra/scripts/upload-site.sh needs: read the ScopeWeb
#     outputs, sync files into the site bucket, and refresh CloudFront. Nothing else.
# No AWS keys are created or stored anywhere. It prints the role ARN for the repository
# variable AWS_DEPLOY_ROLE_ARN.
set -euo pipefail

REPO="${1:-saltylvn/scope}"
STACK="${2:-ScopeWeb}"
REGION="${AWS_REGION:-us-east-2}"
ROLE="scope-github-deploy"
ISSUER="token.actions.githubusercontent.com"

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
output() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
BUCKET="$(output SiteBucket)"
DIST="$(output DistributionId)"
[[ -n "$BUCKET" && "$BUCKET" != "None" && -n "$DIST" && "$DIST" != "None" ]] ||
  { echo "Stack $STACK in $REGION has no SiteBucket or DistributionId output. Deploy it first." >&2; exit 1; }

# GitHub's token names the repository with its numeric IDs as well as its name, as in
# repo:owner@123/name@456:environment:demo (seen in CloudTrail, 2026-12-03). The IDs never change,
# so a renamed or re-created repository of the same name cannot use the role. The repository is
# public, so its IDs come from GitHub's public API.
IDS="$(curl -fsS "https://api.github.com/repos/$REPO" |
  python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["owner"]["id"], r["id"])')"
read -r OWNER_ID REPO_ID <<<"$IDS"
[[ -n "${OWNER_ID:-}" && -n "${REPO_ID:-}" ]] || { echo "Could not look up $REPO on GitHub." >&2; exit 1; }
SUBJECT="repo:${REPO%%/*}@$OWNER_ID/${REPO#*/}@$REPO_ID:environment:demo"

PROVIDER="arn:aws:iam::$ACCOUNT:oidc-provider/$ISSUER"
if aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROVIDER" >/dev/null 2>&1; then
  echo "GitHub identity provider already exists."
else
  aws iam create-open-id-connect-provider --url "https://$ISSUER" --client-id-list sts.amazonaws.com >/dev/null
  echo "Created the GitHub identity provider."
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

cat >"$WORK/trust.json" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Federated": "$PROVIDER" },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "$ISSUER:aud": "sts.amazonaws.com",
        "$ISSUER:sub": "$SUBJECT"
      }
    }
  }]
}
EOF

cat >"$WORK/policy.json" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    { "Sid": "ReadStackOutputs", "Effect": "Allow", "Action": "cloudformation:DescribeStacks",
      "Resource": "arn:aws:cloudformation:$REGION:$ACCOUNT:stack/$STACK/*" },
    { "Sid": "ListSite", "Effect": "Allow", "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::$BUCKET" },
    { "Sid": "WriteSite", "Effect": "Allow", "Action": ["s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::$BUCKET/*" },
    { "Sid": "RefreshCdn", "Effect": "Allow",
      "Action": ["cloudfront:CreateInvalidation", "cloudfront:GetDistribution"],
      "Resource": "arn:aws:cloudfront::$ACCOUNT:distribution/$DIST" }
  ]
}
EOF

if aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name "$ROLE" --policy-document "file://$WORK/trust.json"
  echo "Updated the trust policy of $ROLE."
else
  aws iam create-role --role-name "$ROLE" --max-session-duration 3600 \
    --description "GitHub Actions: upload the Scope demo site ($REPO, environment demo)" \
    --assume-role-policy-document "file://$WORK/trust.json" >/dev/null
  echo "Created $ROLE."
fi
aws iam put-role-policy --role-name "$ROLE" --policy-name upload-site \
  --policy-document "file://$WORK/policy.json"

echo
echo "Set this as the repository variable AWS_DEPLOY_ROLE_ARN:"
aws iam get-role --role-name "$ROLE" --query Role.Arn --output text
