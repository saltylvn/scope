import js from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["**/node_modules/**", "**/dist/**", "**/dist-client/**", "**/test-results/**", "**/playwright-report/**", "**/cdk.out/**", ".venv/**"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
);
