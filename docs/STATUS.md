# Status

**Last updated:** 2026-12-02
**Current phase:** 0 — Foundations (in progress)
**Next task:** 0.1 / 0.2 — owner tasks (account, MFA, Identity Center, budget). Cost decision made (see below). Then 0.4 deploy/destroy and 0.6 OIDC role, which need AWS.

## Phases

- [ ] 0 Foundations
- [ ] 1 Seeded data and the common model
- [ ] 2 Public demo, version 1
- [ ] 3 Backend core
- [ ] 4 Insights complete
- [ ] 5 Agents, approvals, and hours saved
- [ ] 6 Ask-your-data
- [ ] 7 Slack
- [ ] 8 MCP server
- [ ] 9 Live CRMs
- [ ] 10 Client deployment and hardening

## Phase 0 tasks

| # | State | Notes |
|---|---|---|
| 0.1 | Not started | Owner task |
| 0.2 | Not started | Owner task |
| 0.3 | Done | uv + ruff + pytest; pnpm workspace (apps/web, infra) + eslint + vitest; `make check` passes locally |
| 0.4 | Partly done | CDK app with one empty stack; `cdk synth` runs in `make check` with AWS credentials stripped. Bootstrap, deploy, destroy **not done** — needs AWS and the owner's go-ahead |
| 0.5 | Done | `infra/approved-services.json` (approved + forbidden types) and a guard run on every synthesized template. Also blocks on-demand DynamoDB, Lambda in a VPC, provisioned concurrency. A test adds a NAT gateway and proves the guard catches it |
| 0.6 | Not started | Needs AWS |
| 0.7 | Done | This file, linked from README |

## Open questions for the owner

1. Is the AWS account new (created after 15 July 2025) or older? It decides which free-tier programme applies.
2. Credit expiry date (account creation date + 12 months). Recorded here once known; one month before it, review recurring costs for the free stage.
3. Slack risk R1: confirm with Slack before the first paying client.

## Decisions this session

- 2026-12-02, owner: **self-sustaining on price.** AWS credits (about $100) may be used; out-of-pocket cash capped at **$25 per year**; steady state runs on always-free allowances and never needs paid scaling. Paid plan with budget alerts is fine. Two stages: use the credits on purpose in the first year; after they expire, free-cost tools only. Recorded in design sections 18 and 23, build plan 0.2, and AGENTS.md rule 1.
- Pending owner approval: the six-layer AI cost plan (cheap models enforced by IAM, DynamoDB spend counter, per-call limits, pre-generated demo, Budget action that denies Bedrock, no AWS calls in development).

## Verified facts log

See design section 24. Add new verifications here with the date.

- 2026-12-02: AWS Free Tier FAQs and CloudFront flat-rate docs checked; findings in design 3.1. Free-plan accounts are suspended at 6 months and cannot use CloudFront flat-rate plans; Paid plan keeps always-free allowances indefinitely and offers a monthly spend limit (minimum $20) that pauses resources.
- 2026-12-02: tool versions checked on the registries: aws-cdk-lib 2.278.0, aws-cdk CLI 2.1149.0, TypeScript 6.0.3 (TS 7 exists but typescript-eslint supports <6.1), vitest 5.1.2, eslint 9.39, typescript-eslint 8.74, pytest 9.2, ruff 0.17, uv 0.11, pnpm 10.28, Node 22.

## Session notes

- 2026-12-02: Planning session. Design, build plan, mentorship track, and handoff file written. No code yet.
- 2026-12-02: Phase 0 code tasks (0.3, 0.4 synth, 0.5, 0.7). No AWS calls made. The cloud build container has AWS access-key variables of unknown origin; the Makefile strips them so local checks cannot touch an account. Do not use them.
