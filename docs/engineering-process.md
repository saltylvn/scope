# How Scope is built

Scope follows one cycle for the whole project, for every phase, and for every task group inside a phase:

```mermaid
flowchart LR
  P[Plan] --> D[Design] --> B[Build] --> T[Test] --> S[Ship] --> R[Review]
  R -. lessons feed the next plan .-> P
```

The point of the cycle is that each stage leaves a written artifact in this repository. Anyone can follow a feature from the reason it exists to the review that closed it.

## The stages

| Stage | Question it answers | Artifact | Gate before the next stage |
|---|---|---|---|
| **Plan** | Why build this, for whom, and what must never happen? | [Design §1–3](superpowers/specs/2026-12-02-scope-design.md): intent, users, goals, non-goals, **anti-goals**, constraints. [Build plan](build-plan.md): ten phases, each ending in something demoable | Owner agrees on scope and constraints |
| **Design** | How will it work, what else was considered, and what does it cost? | [Design §4–22](superpowers/specs/2026-12-02-scope-design.md): approaches compared with trade-offs, architecture, data model, security, cost guardrails, risks. [Decision log §23](superpowers/specs/2026-12-02-scope-design.md#23-decision-log): who decided what, and why | Each decision is recorded as the owner's or the builder's call; anything unverified is marked **(verify)** |
| **Build** | What exactly changes? | One branch and one pull request per task group, titled with phase and task numbers. Rules for every contributor, human or AI: [AGENTS.md](../AGENTS.md) | Tests are written first |
| **Test** | How do we know it works? | Acceptance checks for every task in the [build plan](build-plan.md). CI runs `make check` (lint, types, tests, infrastructure synth, cost guard) on every pull request | A task is done when its acceptance check passes in CI, not when the code exists |
| **Ship** | Is it live, and did anything cost money? | The public demo (from Phase 2), the cost estimate in design §18, the [cost guard](../infra/approved-services.json) | CI green; cost guard green; README updated so it never claims something unbuilt |
| **Review** | What did we learn, and what changes next time? | [Phase reviews](reviews/): what was built, what was verified, what surprised us, design changes, and the owner's "what I built and why" note. [STATUS](STATUS.md) hands the next session the exact next task | Owner answers that phase's "explain it" questions in the [mentorship track](aws-mentorship.md) |

## Foresight: a habit, not a phase

The cycle produces code; foresight is what makes it age well. Each task group answers four questions in writing, in its pull request and in the design where it matters:

1. **What future problem does this head off?** Choices are recorded with the problem they prevent, not just what they do. Example: the connector's approval carries a fingerprint so an action edited after approval cannot be written ([design §7](superpowers/specs/2026-12-02-scope-design.md#7-connectors)).
2. **What did we leave room for?** Seams for later phases are named: one connector interface so a third CRM is a new file, an `org_id` on every row so multi-tenant stays possible, a `ChatAdapter` so Teams can follow Slack.
3. **Which risks moved?** The [risk register](superpowers/specs/2026-12-02-scope-design.md#20-risks-and-open-questions) is updated when work makes a risk larger, smaller, or newly visible.
4. **What comes next, and what could block it?** [STATUS](STATUS.md) names the next task and anything that could stop it, such as a pending owner decision or an unverified fact.

The [architecture overview](architecture/README.md) gathers the views and the decisions in one place and is kept current as the system grows.

## Rules that keep the cycle honest

- **Design before code.** No task starts without a design section and an acceptance check to point at.
- **Verify, don't recall.** Prices, API versions, and SDK behaviour are checked against current documentation at build time, and the finding is written down with its date ([verified facts log](STATUS.md#verified-facts-log)).
- **Change the design out loud.** When the design turns out wrong, the change is proposed to the owner and recorded in the decision log. Nothing is worked around quietly.
- **Cost is a feature.** A CI check fails any infrastructure change that adds an AWS service outside the [approved list](../infra/approved-services.json) or configures one in a way that costs money.
- **Every phase ships something you can see.** The plan is ordered so the public demo improves at the end of each phase.

## Worked example: a constraint arrives mid-build

On 2026-12-02, during Phase 0, the owner set a new constraint: AWS credits may be used, but out-of-pocket spend must stay under $25 a year, and the build must sustain itself after the credits expire. It went through the cycle like this:

1. **Plan.** The rule was restated in plain terms and checked against the existing design. It conflicted in three places: budget alerts don't stop spending, the Free-plan account's limits, and model token costs.
2. **Design.** Current AWS documentation was checked: Free-plan accounts are suspended at 6 months and can't use CloudFront's flat-rate plan; Paid-plan accounts keep always-free allowances indefinitely and offer a spend limit. Bedrock prices were checked as well. Options were laid out, and the owner chose a two-stage cost plan plus six layers of AI spend control. Both are recorded in [design §9.5, §18, and §23](superpowers/specs/2026-12-02-scope-design.md).
3. **Build / Test.** The rule went into [AGENTS.md](../AGENTS.md) so every future contributor follows it. The affected Phase 5 tasks gained acceptance checks, for example "a test proves a non-approved model ID is denied".
4. **Ship.** Merged through the Phase 0 pull request with CI green.
5. **Review.** Logged in [STATUS](STATUS.md) as a decision with its date and sources.

## Who does what

The owner plans, decides, and reviews. AI coding models do most of the implementation under [AGENTS.md](../AGENTS.md). That file makes the cycle mandatory for them: read the design first, write tests first, verify facts, keep to the cost rules, and hand over through `docs/STATUS.md`. Each decision in the log says whether the owner or the builder made it.
