import { Stack, type StackProps, Tags } from "aws-cdk-lib";
import type { Construct } from "constructs";

// Phase 0: deliberately empty. Later phases add the data lake, functions, and front door here.
export class ScopeStack extends Stack {
  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);
    Tags.of(this).add("project", "scope");
  }
}
