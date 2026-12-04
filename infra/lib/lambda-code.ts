import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { Code } from "aws-cdk-lib/aws-lambda";
import type { Construct } from "constructs";

const DIST = fileURLToPath(new URL("../../dist/lambda/", import.meta.url));

/**
 * The code for a Lambda bundle built by `infra/scripts/build_lambdas.py` (dist/lambda/<name>).
 *
 * `make synth` and the unit tests set the context value `placeholderCode=true`, so they run
 * without building ~200 MB of wheels. Without it (a deploy), a missing bundle fails loudly, so a
 * placeholder is never deployed by accident.
 */
export function lambdaCode(scope: Construct, name: "pipeline" | "api" | "agents" | "slack"): Code {
  const placeholder = String(scope.node.tryGetContext("placeholderCode")) === "true";
  if (placeholder) {
    return Code.fromInline("def handler(event, context):\n    raise RuntimeError('placeholder')\n");
  }
  const dir = `${DIST}${name}`;
  if (existsSync(dir)) return Code.fromAsset(dir);
  throw new Error(`Lambda bundle ${dir} is missing: run \`make lambdas\` before deploying.`);
}
