# Local checks. None of these targets talk to AWS: AWS credentials are removed from the
# environment so `cdk synth` cannot reach an account, and nothing here deploys.
NO_AWS := env -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u AWS_SESSION_TOKEN -u AWS_PROFILE CDK_DISABLE_CLI_TELEMETRY=true

.PHONY: install check lint test synth check-services seed demo-data web web-client e2e lambdas lambda-smoke model-smoke mcp-local

install:
	uv sync
	pnpm install --frozen-lockfile

check: lint test synth check-services

lint:
	uv run ruff check .
	uv run ruff format --check .
	pnpm lint
	pnpm typecheck

# The web tests read dist/demo (the browser's SQL is checked against the Python snapshot).
test: demo-data
	uv run pytest
	$(NO_AWS) pnpm test

synth:
	cd infra && $(NO_AWS) pnpm synth

check-services:
	cd infra && pnpm check-services

# Deterministic demo CRM data for the three seeded companies (build plan 1.2).
SEED ?= 42
seed:
	PYTHONPATH=data/seed uv run python -m scope_seed --seed $(SEED) --out dist/seed

# Seed, map, transform, and write the demo marts and metric catalogue to dist/demo (1.5, 1.6).
PY_PATH := services/common:services/connectors:services/pipeline:services/agents:services/slack:data/seed
demo-data:
	PYTHONPATH=$(PY_PATH) uv run python -m scope_pipeline.demo --seed $(SEED) --out dist/demo
	PYTHONPATH=$(PY_PATH) uv run python -m scope_agents.demo --demo dist/demo
	PYTHONPATH=$(PY_PATH) uv run python -m scope_slack.demo --demo dist/demo

# The MCP server (8.1a) on http://127.0.0.1:8000/mcp over the demo build; stateless, read-only.
MCP_PORT ?= 8000
mcp-local: demo-data
	PYTHONPATH=$(PY_PATH):services/mcp uv run python -m scope_mcp --demo dist/demo --port $(MCP_PORT)

# Build the public demo site into apps/web/dist (task 2.1-2.4).
web: demo-data
	cd apps/web && pnpm build

# The same app for a client deployment: sign-in on, data from the API, no demo files (3.8).
web-client:
	cd apps/web && pnpm build:client

# The demo in real browsers. Locally: E2E_BROWSERS=chromium make e2e (only Chromium may be installed).
e2e: web
	cd apps/web && pnpm e2e

# Lambda bundles for deploy (arm64), into dist/lambda/ (build plan 3.3). Downloads wheels only.
lambdas:
	uv run python infra/scripts/build_lambdas.py

# Build the pipeline bundle for this machine and build the demo marts with nothing else on the
# path: proves the trimmed bundle is complete.
lambda-smoke:
	uv run python infra/scripts/build_lambdas.py --smoke

# Calls Bedrock for real and spends credits: run by hand, only with the owner's approval (5.1).
model-smoke:
	PYTHONPATH=$(PY_PATH) uv run python -m scope_agents.smoke --i-approve-spend
