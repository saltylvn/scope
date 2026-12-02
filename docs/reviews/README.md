# Phase reviews

The **Review** stage of the [build cycle](../engineering-process.md). One file per phase, written when the phase's acceptance checks pass: `phase-0.md`, `phase-1.md`, and so on.

Each review uses this template:

```markdown
# Phase N review — <name>

**Dates:** start → end · **Pull requests:** links

## What was built
Plain-language summary and a link to what is visible in the demo.

## Acceptance checks
Each task, its check, and the evidence (CI run, screenshot, test name).

## What was verified
Facts checked against current documentation, with dates.

## What surprised us
Where the design was wrong or incomplete, and the decision-log entry that fixed it.

## Cost
Estimate versus measured, against the always-free allowances and the $25-per-year cap.

## What I built and why (owner's note)
A short note in the owner's words, written for a hiring manager.

## Looking ahead
Decisions made this phase for the sake of later phases, risks that moved, and what could block the next phase.

## Next
What the next phase starts with, and any carried-over risks.
```
