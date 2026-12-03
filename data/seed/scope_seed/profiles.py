"""The three demo companies. All names are invented; all email domains end in `.example`."""

from dataclasses import dataclass

HUBSPOT_STAGES = (
    "appointmentscheduled",
    "qualifiedtobuy",
    "presentationscheduled",
    "decisionmakerboughtin",
    "contractsent",
)
PIPEDRIVE_STAGES = (
    "Lead In",
    "Estimate Scheduled",
    "Estimate Sent",
    "Negotiation",
    "Job Scheduled",
)


@dataclass(frozen=True)
class Profile:
    org_id: str
    name: str
    source: str  # "hubspot" or "pipedrive"
    tz: str
    owners: int
    base_orgs: int
    recent_leads: int
    stages: tuple[str, ...]
    amount: tuple[int, int]
    win_rate: float
    renewal_share: float
    lead_sources: tuple[str, ...]
    services: tuple[str, ...]
    renewal_service: str
    client_kind: str  # "business" or "household"
    stale: int
    past_due: int
    slow: int
    waiting: int
    drifting: int
    # Data quality (task 4.6), planted only on records older than 180 days so the insights on
    # recent activity stay as they are. Each company gets a different readiness score.
    missing_email: float  # share of older contacts with no email
    duplicates: int  # older contacts entered twice with the same email
    unlinked: float  # share of older activities on closed deals not linked to the deal
    dormant: int  # old companies with a contact and no activity at all


HUBSPOT_SOURCES = (
    "ORGANIC_SEARCH",
    "REFERRALS",
    "SOCIAL_MEDIA",
    "PAID_SOCIAL",
    "DIRECT_TRAFFIC",
    "EMAIL_MARKETING",
)

PROFILES = (
    Profile(
        org_id="lumen-lark-creative",
        name="Lumen & Lark Creative",
        source="hubspot",
        tz="America/Los_Angeles",
        owners=5,
        base_orgs=80,
        recent_leads=10,
        stages=HUBSPOT_STAGES,
        amount=(2500, 40000),
        win_rate=0.32,
        renewal_share=0.35,
        lead_sources=HUBSPOT_SOURCES,
        services=(
            "Brand refresh",
            "Website redesign",
            "Paid social retainer",
            "SEO retainer",
            "Content retainer",
        ),
        renewal_service="Retainer renewal",
        client_kind="business",
        stale=5,
        past_due=3,
        slow=5,
        waiting=3,
        drifting=2,
        missing_email=0.02,
        duplicates=2,
        unlinked=0.05,
        dormant=4,
    ),
    Profile(
        org_id="ridgeline-managed-it",
        name="Ridgeline Managed IT",
        source="hubspot",
        tz="America/Denver",
        owners=4,
        base_orgs=60,
        recent_leads=8,
        stages=HUBSPOT_STAGES,
        amount=(6000, 90000),
        win_rate=0.38,
        renewal_share=0.45,
        lead_sources=HUBSPOT_SOURCES,
        services=(
            "Managed services agreement",
            "Microsoft 365 migration",
            "Network refresh",
            "Security assessment",
            "Backup and recovery",
        ),
        renewal_service="Managed services renewal",
        client_kind="business",
        stale=4,
        past_due=3,
        slow=4,
        waiting=2,
        drifting=2,
        missing_email=0.2,
        duplicates=14,
        unlinked=0.45,
        dormant=30,
    ),
    Profile(
        org_id="cedar-pine-home",
        name="Cedar & Pine Home Services",
        source="pipedrive",
        tz="America/Chicago",
        owners=4,
        base_orgs=180,
        recent_leads=14,
        stages=PIPEDRIVE_STAGES,
        amount=(250, 14000),
        win_rate=0.45,
        renewal_share=0.25,
        lead_sources=("Web form", "Phone", "Referral", "Google Ads", "Yard sign"),
        services=(
            "HVAC tune-up",
            "Water heater replacement",
            "Furnace install",
            "Plumbing repair",
            "Drain cleaning",
        ),
        renewal_service="Annual maintenance plan",
        client_kind="household",
        stale=4,
        past_due=3,
        slow=6,
        waiting=3,
        drifting=2,
        missing_email=0.55,
        duplicates=50,
        unlinked=0.85,
        dormant=110,
    ),
)
