<!-- Title: "Phase N (tasks): short description". Every section maps to a stage of the build cycle (docs/engineering-process.md). -->

## Plan
Which phase and tasks, and why now.

## Design
Design sections this follows (link). Any change to the design and its decision-log entry.

## Build
What changed, in plain language.

## Test
Acceptance checks from the build plan and how each is met. Tests written first.

## Ship
- [ ] `make check` green in CI
- [ ] Cost guard green; any new AWS resource is on the approved list and the cost estimate (design §18) is updated
- [ ] README and `docs/STATUS.md` updated

## Foresight
- Future problem this heads off:
- Room left for later (seams, interfaces, `org_id`, adapters):
- Risks that moved (link design §20 if updated):
- What comes next, and what could block it:

## Review
Anything surprising, anything verified (with date), open questions for the owner.
