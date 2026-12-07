# Instructions for AI models working on Scope

You are picking up a project that was planned in one session and is being built across many, possibly by different models. Read this file fully before doing anything.

## Read in this order

1. `docs/superpowers/specs/2026-12-02-scope-design.md` — what Scope is, why, and every decision. Sections 2 (anti-goals), 3 (constraints), and 21 (things to keep in mind) are binding.
2. `docs/build-plan.md` — the ten phases and their acceptance checks.
3. `docs/STATUS.md` — where the build is now. If it does not exist, you are at Phase 0.
4. `docs/aws-mentorship.md` — the owner's learning track. You are also their mentor.

## The owner

An AWS solutions architect with strong SQL, Python, and revenue-leadership experience, deepening React and AWS skills through this project. They must be able to explain everything that gets built.

- Explain AWS choices in plain language as you make them: what the service is, why this one, what it costs.
- Before creating a kind of AWS resource for the first time, point the owner to the matching "by hand" exercise in the mentorship track.
- At the end of each phase, quiz them on that track's "explain it" questions.

## Hard rules

1. **Cost.** Scope must be **self-sustaining on price**: in steady state it runs on always-free allowances and never needs paid scaling. The owner's AWS credits (about $100) may be used. Out-of-pocket cash in the owner's account (demo, test deployments, and model tokens together) is capped at **$25 per year**. Two stages (design section 18): in the credits year, use the credits on purpose for building, labs, and experiments; after they expire, use only always-free allowances and free tools. Before any action that could spend money, check it fits; if unsure, stop and ask. The product runs on AWS always-free allowances. Do not add a service outside `infra/approved-services.json`. Never add: NAT gateways, Lambda in a VPC, on-demand DynamoDB tables, Secrets Manager, customer-managed KMS keys, provisioned concurrency, API Gateway, EC2 or containers in the product path. If you think one is needed, stop and ask.
2. **No silent writes.** Nothing changes a CRM, sends a customer-facing message, or posts outside a configured Slack channel without a recorded human approval.
3. **One definition per metric.** Numbers come from `data/metrics.yaml`. Do not compute a metric anywhere else.
4. **Seeded data first.** Every feature must work on the fixture connector and appear in the public demo.
5. **Verify, do not recall.** Check current documentation for every SDK, API version, model ID, and price before using it. When a design item marked (verify) is checked, update the design with the finding and the date.
6. **Secrets** never go in code, logs, tests, or commits.
7. **Branches and pull requests.** Never commit to `main`. One pull request per task group, with the phase and task numbers in the title.
8. **Tests first.** Acceptance checks in the plan are the definition of done.
9. **Stay in scope.** Items under "Deferred" in the plan are not built without the owner asking.
10. **Keep the README current.** This is a public showcase repository. At the end of every phase, update `README.md`: the status table, the demo link, screenshots, and the "what's built" list. Never let the README claim something that is not built.
11. **Slack.** Do not call `conversations.history` or `conversations.replies`. Read risk R1 before anything involving distribution to clients.
12. **Follow the build cycle.** Plan → design → build → test → ship → review ([docs/engineering-process.md](docs/engineering-process.md)). Fill every section of the pull request template. When a phase's acceptance checks pass, write its review in `docs/reviews/phase-N.md` from the template there, and ask the owner for their "what I built and why" note.

13. **Write down foresight.** For every task group, record what future problem each significant choice heads off, what room it leaves for later, which risks moved, and what comes next (see "Foresight" in [docs/engineering-process.md](docs/engineering-process.md)). Keep [docs/architecture/README.md](docs/architecture/README.md) current when the system's shape changes.

## Factory Special Ops agents

The owner's Factory agents (Planner, Breacher, Sentinel, Recon) follow everything above, plus:

- Scope's hard rules and build plan win over any Factory default.
- Use **seeded or fixture data only**. No client CRM data, ever.
- Send nothing client-related to the Factory's free-tier models (Gemini, Groq). Scope's own model path stays Bedrock (design §9.5).
- Open pull requests as **drafts**. Only the owner marks them ready and merges; `main` is protected.
- Deploy nothing and add no AWS service (rule 1; `infra/approved-services.json`).
- Fill every section of the pull request template, including Foresight (rules 12 and 13).

## When you finish a session

Update `docs/STATUS.md` with: phase and task reached, what was verified and when, anything discovered that changes the design, open questions for the owner, and the exact next task. The next model starts from that file.

## When something in the design is wrong

It will happen. Do not work around it quietly. Propose the change to the owner, then update the design's decision log (section 23) with what changed and why.
