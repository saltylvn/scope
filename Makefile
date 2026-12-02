# Local checks. None of these targets talk to AWS: AWS credentials are removed from the
# environment so `cdk synth` cannot reach an account, and nothing here deploys.
NO_AWS := env -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u AWS_SESSION_TOKEN -u AWS_PROFILE CDK_DISABLE_CLI_TELEMETRY=true

.PHONY: install check lint test synth check-services seed demo-data

install:
	uv sync
	pnpm install --frozen-lockfile

check: lint test synth check-services

lint:
	uv run ruff check .
	uv run ruff format --check .
	pnpm lint
	pnpm typecheck

test:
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
PY_PATH := services/common:services/connectors:services/pipeline:data/seed
demo-data:
	PYTHONPATH=$(PY_PATH) uv run python -m scope_pipeline.demo --seed $(SEED) --out dist/demo
