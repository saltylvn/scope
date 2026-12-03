#!/usr/bin/env bash
# Upload the built demo site (apps/web/dist) to the ScopeWeb bucket and refresh CloudFront.
# Build plan 2.6. Run by .github/workflows/deploy.yml with short-lived OIDC credentials; it can
# also be run by the owner from a signed-in shell. It never creates or deletes AWS resources.
#
#   infra/scripts/upload-site.sh [stack-name] [build folder]
#     ScopeWeb apps/web/dist           the public demo (default)
#     Scope    apps/web/dist-client    a client deployment (build plan 3.8; `make web-client`)
#
# Cache rules:
#   assets/*            hashed file names, cached for a year
#   demo/*              rebuilt daily, cached for 5 minutes
#   everything else     (index.html, manifest, icons) revalidated on every visit
# The DuckDB engine (.wasm, ~36 MB) is gzip-compressed here, because CloudFront compresses only
# files under 10 MB. Every target browser accepts gzip.
set -euo pipefail

STACK="${1:-ScopeWeb}"
SITE="${2:-apps/web/dist}"
REGION="${AWS_REGION:-us-east-2}"

[[ -f "$SITE/index.html" ]] || { echo "No build at $SITE. Run 'make web' first." >&2; exit 1; }

output() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
BUCKET="$(output SiteBucket)"
DIST="$(output DistributionId)"
[[ -n "$BUCKET" && "$BUCKET" != "None" ]] || { echo "Stack $STACK has no SiteBucket output." >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cp -R "$SITE"/. "$WORK"/
for f in "$WORK"/assets/*.wasm; do
  gzip -9 -n -c "$f" > "$f.gz" && mv "$f.gz" "$f"
done

echo "Uploading to s3://$BUCKET"
# 1. Hashed assets first, so a new index.html never points at files that are not there yet.
aws s3 sync "$WORK/assets" "s3://$BUCKET/assets" --exclude "*.wasm" \
  --cache-control "public, max-age=31536000, immutable"
aws s3 sync "$WORK/assets" "s3://$BUCKET/assets" --exclude "*" --include "*.wasm" \
  --content-type "application/wasm" --content-encoding "gzip" \
  --cache-control "public, max-age=31536000, immutable"
# 2. Demo data (the public demo only; a client's data comes from its API).
if [[ -d "$WORK/demo" ]]; then
  aws s3 sync "$WORK/demo" "s3://$BUCKET/demo" --delete --exclude "*.arrow" \
    --cache-control "public, max-age=300"
  aws s3 sync "$WORK/demo" "s3://$BUCKET/demo" --delete --exclude "*" --include "*.arrow" \
    --content-type "application/vnd.apache.arrow.stream" --cache-control "public, max-age=300"
fi
# 3. The shell last.
aws s3 sync "$WORK" "s3://$BUCKET" --exclude "assets/*" --exclude "demo/*" \
  --cache-control "no-cache"
# Old hashed assets are left in place: a visitor holding the previous index.html can still load
# them. They are a few MB; prune by hand if the bucket ever grows (it is cents per GB-month).

echo "Invalidating CloudFront $DIST"
# One wildcard path counts as one of the 1,000 free invalidation paths each month.
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" --query "Invalidation.Id" --output text
echo "Site: https://$(aws cloudfront get-distribution --id "$DIST" --query 'Distribution.DomainName' --output text)"
