"""The AI readiness report (build plan 4.6, design §13).

The `readiness` mart scores each check in SQL. This module adds the words: what each check means,
what is holding the score down, the three fixes that matter most, and which agents are safe to
switch on now. Every number in the report is a value from the mart; nothing here calls a model.

Why an agent waits for a score: an agent that drafts follow-ups from a CRM where half the calls
are not linked to their deal will write confident, wrong messages. The gate is the honest answer
to "can we switch it on yet?", and the fix list is how to get there.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import duckdb

READY = 70  # an area at or above this does not hold an agent back
FIX_BELOW = 95  # a check under this many points is worth fixing

AREAS = {
    "completeness": "Record completeness",
    "hygiene": "Pipeline hygiene",
    "activity": "Activity logging",
    "duplicates": "Duplicate records",
    "freshness": "Data freshness",
}


@dataclass(frozen=True)
class Check:
    label: str  # what passing means, with {good} and {total}
    fix: str


CHECKS = {
    "contacts_with_email": Check(
        "{good} of {total} contacts have an email address",
        "Add email addresses to the {bad} contacts without one, so replies can be matched.",
    ),
    "contacts_with_company": Check(
        "{good} of {total} contacts belong to a company",
        "Attach the {bad} loose contacts to their company.",
    ),
    "open_deals_with_amount": Check(
        "{good} of {total} open deals have an amount",
        "Put an amount on the {bad} open deals without one; the forecast skips them.",
    ),
    "open_deals_with_close_date": Check(
        "{good} of {total} open deals have a close date",
        "Give the {bad} open deals without a close date one.",
    ),
    "open_deals_with_owner": Check(
        "{good} of {total} open deals have an owner",
        "Assign an owner to the {bad} open deals nobody owns.",
    ),
    "open_deals_moving": Check(
        "{good} of {total} open deals moved in the last 30 days",
        "Update or close the {bad} stale deals.",
    ),
    "open_deals_on_time": Check(
        "{good} of {total} open deals have a close date still ahead",
        "Move the close date, or close as lost, on the {bad} past-due deals.",
    ),
    "activities_linked_to_deal": Check(
        "{good} of {total} calls, emails and meetings during a deal are linked to it",
        "Log calls and emails against the deal, not only the contact: {bad} are not linked.",
    ),
    "closed_deals_with_activity": Check(
        "{good} of {total} closed deals have activity logged against them",
        "{bad} closed deals have no activity on record; log activity on deals as they happen.",
    ),
    "unique_contacts": Check(
        "{good} of {total} contacts with an email are not duplicates",
        "Merge the {bad} duplicate contacts.",
    ),
    "unique_companies": Check(
        "{good} of {total} companies have a name no other company has",
        "Merge the {bad} companies entered twice.",
    ),
    "companies_touched_this_year": Check(
        "{good} of {total} companies had any activity in the last year",
        "Archive or re-engage the {bad} companies nobody has contacted in a year.",
    ),
    "activity_in_last_two_days": Check(
        "The newest activity is from the last two days",
        "Check the CRM connection: nothing new has arrived in two days.",
    ),
}


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    does: str
    needs: dict[str, str]  # area -> why the agent needs it


# The design §9 library. An agent is safe to switch on when every area it relies on scores at
# least READY.
AGENTS = (
    Agent(
        "pipeline_hygiene",
        "Pipeline hygiene",
        "Finds stale and past-due deals and drafts the follow-up for approval.",
        {"completeness": "it needs each deal's owner, amount and close date"},
    ),
    Agent(
        "analyst",
        "Analyst (ask your data)",
        "Answers questions from the numbers, with the query behind each answer.",
        {
            "completeness": "answers are only as complete as the records",
            "duplicates": "duplicates count the same customer twice",
        },
    ),
    Agent(
        "briefing",
        "Briefing",
        "Writes the weekly business review on Monday morning.",
        {
            "activity": "the review reads what happened on each deal",
            "freshness": "a review of old data is misleading",
        },
    ),
    Agent(
        "lead_watch",
        "Lead watch",
        "Flags leads past the response target to their owner.",
        {"activity": "it can only see replies that are logged"},
    ),
    Agent(
        "client_watch",
        "Client watch",
        "Flags clients that turn yellow or red.",
        {
            "activity": "client health is measured from logged calls, emails and meetings",
            "duplicates": "a duplicate contact splits one client's history in two",
        },
    ),
)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def build_readiness(con: duckdb.DuckDBPyConnection, as_of: str) -> dict[str, Any]:
    cur = con.execute("SELECT area, id, good, total, rate, points FROM readiness")
    rows = [dict(zip([d[0] for d in cur.description], r, strict=True)) for r in cur.fetchall()]

    checks = []
    for r in rows:
        spec = CHECKS[r["id"]]
        good, total = int(r["good"]), int(r["total"])
        bad = total - good
        checks.append(
            {
                "id": r["id"],
                "area": r["area"],
                "good": good,
                "total": total,
                "rate": round(float(r["rate"]), 4),
                "points": int(r["points"]),
                "label": spec.label.format(good=good, total=total),
                "fix": spec.fix.format(bad=bad) if int(r["points"]) < FIX_BELOW else None,
            }
        )

    areas = []
    for area, label in AREAS.items():
        mine = [c for c in checks if c["area"] == area]
        score = round(sum(c["points"] for c in mine) / len(mine))
        weakest = min(mine, key=lambda c: (c["points"], c["id"]))
        areas.append(
            {
                "id": area,
                "label": label,
                "score": score,
                "status": "Ready" if score >= READY else "Needs work",
                "holding_down": weakest["label"] if weakest["points"] < FIX_BELOW else None,
                "checks": mine,
            }
        )
    by_area = {a["id"]: a for a in areas}
    score = round(sum(a["score"] for a in areas) / len(areas))

    # The three fixes that matter most: the checks with the fewest points; a tie goes to the one
    # with more records to fix.
    fixes = sorted(
        (c for c in checks if c["fix"]),
        key=lambda c: (c["points"], -(c["total"] - c["good"]), c["id"]),
    )[:3]

    agents = []
    for agent in AGENTS:
        blocked = [
            (area, why) for area, why in agent.needs.items() if by_area[area]["score"] < READY
        ]
        agents.append(
            {
                "id": agent.id,
                "name": agent.name,
                "does": agent.does,
                "ready": not blocked,
                "why": (
                    "Safe to switch on: "
                    + " and ".join(
                        f"{by_area[a]['label'].lower()} scores {by_area[a]['score']}"
                        for a in agent.needs
                    )
                    + "."
                    if not blocked
                    else "Not yet: "
                    + "; ".join(
                        f"{by_area[a]['label'].lower()} scores {by_area[a]['score']} "
                        f"(needs {READY}), and {why}"
                        for a, why in blocked
                    )
                    + "."
                ),
            }
        )

    ready = [a for a in agents if a["ready"]]
    weak = [a["label"].lower() for a in areas if a["score"] < READY]
    return {
        "as_of": as_of,
        "score": score,
        "status": "Ready" if score >= READY and not weak else "Needs work",
        "summary": (
            f"Readiness {score} of 100. "
            + (
                f"Held down by {' and '.join(weak)}. "
                if weak
                else f"Every area scores at least {READY}. "
            )
            + f"{_plural(len(ready), 'agent')} of {len(agents)} can be switched on now."
        ),
        "areas": areas,
        "fixes": [{"check": c["id"], "area": c["area"], "fix": c["fix"]} for c in fixes],
        "agents": agents,
        "threshold": READY,
    }
