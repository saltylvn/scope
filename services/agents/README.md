# Agents (build plan Phase 5, design section 9)

| File | What it does |
|---|---|
| `definitions/*.yaml` | One agent each: persona, trigger, tools, autonomy, settings, minutes saved, model tier. A file alone adds an agent. |
| `scope_agents/approved_models.json` | The only Bedrock models agents may call, with prices and tiers. CDK reads it for the IAM allowlist. |
| `scope_agents/models.py` | Tier resolution, providers (`none`, `bedrock`, `ollama`, `recorded`), `RecordedModel` for tests. |
| `scope_agents/budget.py`, `guard.py` | Monthly spend counter with worst-case reservation; `GuardedModel` applies it and the step limit before every model turn. |
| `scope_agents/tools.py` | Tool registry: `get_metric`, `list_records`, `propose_action`, `get_weekly_review`. |
| `scope_agents/actions.py` | Proposed actions and the approval path; `execute_write` refuses anything not approved. |
| `scope_agents/library.py` | Each agent's rule logic (fallback) and the check that verifies a model's output. |
| `scope_agents/runner.py` | The shared runner. |
| `scope_agents/outside_tools.py` | Scope as an MCP client: allowlisted outside servers (none by default); read tools return quoted data, write tools only propose. |
| `scope_agents/smoke.py` | The live model test (`make model-smoke`): real Bedrock calls, run by hand with the owner's approval, capped at $0.25. |
| `scope_agents/hours.py` | Hours saved. |
| `scope_agents/lambdas.py` | The scheduled Lambda entry point. |
| `scope_agents/demo.py` | Demo output for the public site, models off. |

Models are off by default (`MODEL_PROVIDER=none`): every agent runs its rules and nothing calls Bedrock. Tests use recorded replies only.

Try an agent locally with no AWS: `uv run pytest services/agents -q`.
