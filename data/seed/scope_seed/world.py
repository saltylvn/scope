"""Build one company's CRM history in a neutral shape, with planted problems.

Everything is driven by one `random.Random`, seeded from the run seed and the company id, and
by `today`. The same inputs always give the same world. Renderers then turn the world into
HubSpot-shaped or Pipedrive-shaped raw files.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .names import BUSINESS_A, BUSINESS_B, FIRST, LAST
from .profiles import Profile

DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)


@dataclass
class Owner:
    id: int
    first: str
    last: str
    email: str
    team: str


@dataclass
class Org:
    id: int
    name: str
    domain: str
    owner_id: int
    created_at: datetime
    lifecycle: str = "lead"


@dataclass
class Person:
    id: int
    org_id: int
    first: str
    last: str
    email: str | None
    created_at: datetime
    source: str


@dataclass
class Deal:
    id: int
    org_id: int
    person_id: int
    owner_id: int
    name: str
    status: str  # open | won | lost
    stage: int  # index of the current or last open stage
    amount: int
    close_date: date
    created_at: datetime
    closed_at: datetime | None
    deal_type: str  # new | renewal


@dataclass
class StageChange:
    deal_id: int
    stage: int | str  # open stage index, or "won" / "lost"
    at: datetime


@dataclass
class Act:
    kind: str  # call | email | meeting | note | task
    direction: str  # inbound | outbound | internal
    owner_id: int
    person_id: int | None
    org_id: int
    deal_id: int | None
    at: datetime
    id: int = 0


@dataclass
class World:
    profile: Profile
    today: date
    now: datetime
    owners: list[Owner] = field(default_factory=list)
    orgs: list[Org] = field(default_factory=list)
    people: list[Person] = field(default_factory=list)
    deals: list[Deal] = field(default_factory=list)
    stage_changes: list[StageChange] = field(default_factory=list)
    acts: list[Act] = field(default_factory=list)
    planted: dict = field(default_factory=dict)


class Builder:
    def __init__(self, profile: Profile, seed: int, today: date):
        self.p = profile
        self.rng = random.Random(f"{seed}:{profile.org_id}")  # noqa: S311 (demo data, not security)
        self.tz = ZoneInfo(profile.tz)
        now = datetime.combine(today, time(0), tzinfo=UTC) + DAY
        self.w = World(profile=profile, today=today, now=now)
        self.used_names: set[str] = set()

    # ------------------------------------------------------------------ helpers

    @property
    def now(self) -> datetime:
        return self.w.now

    def between(self, a: datetime, b: datetime) -> datetime:
        return (a + (b - a) * self.rng.random()).replace(microsecond=0)

    def days_ago(self, lo: float, hi: float) -> datetime:
        return (self.now - DAY * self.rng.uniform(lo, hi)).replace(microsecond=0)

    def weekday_back(self, lo: int, hi: int) -> date:
        d = self.w.today - DAY * self.rng.randint(lo, hi)
        while d.weekday() >= 5:
            d -= DAY
        return d

    def business_moment(self, d: date) -> datetime:
        local = datetime.combine(
            d, time(self.rng.randint(9, 14), self.rng.randint(0, 59)), tzinfo=self.tz
        )
        return local.astimezone(UTC)

    def add_act(self, kind, direction, org: Org, at, person_id=None, deal_id=None):
        self.w.acts.append(Act(kind, direction, org.owner_id, person_id, org.id, deal_id, at))

    def primary(self, org: Org) -> Person:
        return next(p for p in self.w.people if p.org_id == org.id)

    # ------------------------------------------------------------------ entities

    def make_owners(self):
        for i in range(self.p.owners):
            first, last = FIRST[(i * 7) % len(FIRST)], LAST[(i * 11) % len(LAST)]
            team = "Sales" if i < (self.p.owners + 1) // 2 else "Account Management"
            slug = self.p.org_id.split("-")[0]
            self.w.owners.append(
                Owner(i + 1, first, last, f"{first}.{last}@{slug}.example".lower(), team)
            )

    def org_name(self) -> tuple[str, str]:
        for _ in range(1000):
            if self.p.client_kind == "household":
                name = f"{self.rng.choice(LAST)} Residence"
                if self.rng.random() < 0.15:
                    name = f"{self.rng.choice(BUSINESS_A)} Property Management"
            else:
                name = f"{self.rng.choice(BUSINESS_A)} {self.rng.choice(BUSINESS_B)}"
            if name not in self.used_names:
                self.used_names.add(name)
                slug = "".join(ch for ch in name.lower() if ch.isalnum())
                return name, f"{slug}.example"
            if self.p.client_kind == "household":
                self.used_names.add(name)
                name = f"{name} {len(self.used_names)}"
                self.used_names.add(name)
                slug = "".join(ch for ch in name.lower() if ch.isalnum())
                return name, f"{slug}.example"
        raise RuntimeError("ran out of names")

    def new_org(self, created_at: datetime) -> Org:
        name, domain = self.org_name()
        owner = self.rng.choice(self.w.owners)
        org = Org(len(self.w.orgs) + 1, name, domain, owner.id, created_at)
        self.w.orgs.append(org)
        return org

    def new_person(self, org: Org, created_at: datetime) -> Person:
        first, last = self.rng.choice(FIRST), self.rng.choice(LAST)
        if self.p.client_kind == "household":
            email = f"{first}.{last}{self.rng.randint(1, 99)}@mail.example".lower()
        else:
            email = f"{first}.{last}@{org.domain}".lower()
        person = Person(
            len(self.w.people) + 1,
            org.id,
            first,
            last,
            email,
            created_at,
            self.rng.choice(self.p.lead_sources),
        )
        self.w.people.append(person)
        return person

    def respond(self, org: Org, person: Person, delay: timedelta):
        kind = self.rng.choice(("call", "email"))
        self.add_act(kind, "outbound", org, person.created_at + delay, person.id)

    def usual_delay(self) -> timedelta:
        if self.rng.random() < 0.8:
            return MINUTE * self.rng.randint(5, 50)
        return HOUR * self.rng.uniform(3, 72)

    # ------------------------------------------------------------------ deals

    def new_deal(
        self,
        org: Org,
        created_at: datetime,
        status: str,
        stage: int,
        close_date: date,
        closed_at: datetime | None,
        deal_type: str = "new",
    ) -> Deal:
        lo, hi = self.p.amount
        service = (
            self.p.renewal_service if deal_type == "renewal" else self.rng.choice(self.p.services)
        )
        deal = Deal(
            len(self.w.deals) + 1,
            org.id,
            self.primary(org).id,
            org.owner_id,
            f"{org.name} – {service}",
            status,
            stage,
            self.rng.randrange(lo, hi, 50),
            close_date,
            created_at,
            closed_at,
            deal_type,
        )
        self.w.deals.append(deal)
        return deal

    def stage_path(self, deal: Deal, last_change: datetime, final: str | None = None):
        steps: list[int | str] = list(range(deal.stage + 1))
        if final:
            steps.append(final)
        n = len(steps)
        for i, step in enumerate(steps):
            at = (
                deal.created_at
                if i == 0
                else deal.created_at + (last_change - deal.created_at) * (i / (n - 1))
            )
            self.w.stage_changes.append(StageChange(deal.id, step, at.replace(microsecond=0)))

    def deal_activity(
        self,
        org: Org,
        deal: Deal,
        start: datetime,
        end: datetime,
        two_way: bool = True,
        final: datetime | None = None,
    ):
        t = start + HOUR * self.rng.uniform(1, 30)
        while t < end:
            self.add_act(
                self.rng.choice(("call", "email")), "outbound", org, t, deal.person_id, deal.id
            )
            if two_way and self.rng.random() < 0.4:
                reply = t + HOUR * self.rng.uniform(2, 40)
                if reply < end:
                    kind = "meeting" if self.rng.random() < 0.3 else "email"
                    self.add_act(
                        kind,
                        "inbound" if kind == "email" else "outbound",
                        org,
                        reply,
                        deal.person_id,
                        deal.id,
                    )
            roll = self.rng.random()
            if roll < 0.2:
                self.add_act("note", "internal", org, t + MINUTE * 10, None, deal.id)
            elif roll < 0.3:
                self.add_act("task", "internal", org, t + MINUTE * 20, None, deal.id)
            t += DAY * self.rng.uniform(3, 10)
        if final:
            self.add_act("email", "outbound", org, final, deal.person_id, deal.id)

    def closed_deal(self, org: Org, created: datetime, won: bool | None = None):
        if won is None:
            won = self.rng.random() < self.p.win_rate
        closed_at = created + DAY * self.rng.uniform(20, 90)
        # A deal never closes in the future: recent deals close in the last few days at latest.
        closed_at = min(closed_at, self.now - DAY * self.rng.uniform(1, 6)).replace(microsecond=0)
        stage = len(self.p.stages) - 1 if won else self.rng.randrange(len(self.p.stages))
        deal = self.new_deal(
            org, created, "won" if won else "lost", stage, closed_at.date(), closed_at
        )
        self.stage_path(deal, closed_at, "won" if won else "lost")
        self.deal_activity(org, deal, created, closed_at)

    def open_deal(
        self,
        org: Org,
        created: datetime,
        deal_type: str = "new",
        close_in: tuple[int, int] = (7, 90),
    ) -> Deal:
        last_change = max(created + HOUR, self.days_ago(1, 20))
        stage = self.rng.randrange(len(self.p.stages)) if last_change > created + HOUR else 0
        close = self.w.today + DAY * self.rng.randint(*close_in)
        deal = self.new_deal(org, created, "open", stage, close, None, deal_type)
        self.stage_path(deal, last_change)
        self.deal_activity(org, deal, created, self.now - DAY, final=self.days_ago(1, 9))
        return deal

    # ------------------------------------------------------------------ phases

    def base(self):
        for _ in range(self.p.base_orgs):
            created = self.between(self.now - DAY * 540, self.now - DAY * 30)
            org = self.new_org(created)
            first = self.new_person(org, created)
            self.respond(org, first, self.usual_delay())
            extra_end = min(self.now - DAY * 30, created + DAY * 300)
            for _ in range(self.rng.choice((0, 0, 1, 1, 2))):
                if extra_end > created + DAY:
                    p = self.new_person(org, self.between(created + DAY, extra_end))
                    self.respond(org, p, self.usual_delay())
            for _ in range(self.rng.choices((0, 1, 2, 3), (30, 45, 20, 5))[0]):
                d_created = self.between(created + DAY, self.now - DAY * 5)
                if d_created < self.now - DAY * 100:
                    self.closed_deal(org, d_created)
                elif d_created < self.now - DAY * 25 and self.rng.random() < 0.5:
                    # recent deals close too, so this quarter has wins and losses to show
                    self.closed_deal(org, d_created)
                else:
                    self.open_deal(org, d_created)
        # Long-standing clients with nothing open: the quiet and drifting clients are planted on
        # these, so the plant never depends on how the random history turned out.
        self.anchors = []
        for _ in range(1 + self.p.drifting):
            org = self.new_org(self.days_ago(420, 520))
            self.respond(org, self.new_person(org, org.created_at), self.usual_delay())
            self.closed_deal(org, org.created_at + DAY * self.rng.uniform(10, 40), won=True)
            self.anchors.append(org)

    def set_lifecycles(self):
        for org in self.w.orgs:
            deals = [d for d in self.w.deals if d.org_id == org.id]
            if any(d.status == "won" for d in deals):
                org.lifecycle = "customer"
            elif any(d.status == "open" for d in deals):
                org.lifecycle = "prospect"
            else:
                org.lifecycle = "lead"

    def account_activity(self, org: Org, until: datetime, last_two_way: datetime):
        first_win = min(
            d.closed_at for d in self.w.deals if d.org_id == org.id and d.status == "won"
        )
        person = self.primary(org)
        t = first_win + DAY * self.rng.uniform(5, 15)
        while t < until:
            self.add_act("email", "outbound", org, t, person.id)
            if self.rng.random() < 0.8:
                self.add_act("email", "inbound", org, t + HOUR * self.rng.uniform(3, 40), person.id)
            if self.rng.random() < 0.25:
                self.add_act(
                    "meeting", "outbound", org, t + DAY * self.rng.uniform(2, 6), person.id
                )
            t += DAY * self.rng.uniform(10, 25)
        self.add_act("email", "inbound", org, last_two_way, person.id)

    def customers(self):
        customers = [o for o in self.w.orgs if o.lifecycle == "customer"]
        chosen = list(self.anchors)
        self.rng.shuffle(chosen)
        quiet, drifting = chosen[0], chosen[1:]

        for org in customers:
            if org is quiet:
                cutoff = self.days_ago(60, 75)
                self.account_activity(org, cutoff - DAY * 5, cutoff)
                renewal_created = cutoff + DAY * self.rng.uniform(5, 15)
                deal = self.new_deal(
                    org,
                    renewal_created.replace(microsecond=0),
                    "open",
                    1,
                    self.w.today + DAY * self.rng.randint(20, 40),
                    None,
                    "renewal",
                )
                self.stage_path(deal, self.days_ago(3, 12))
                t = cutoff + DAY * 7
                while t < self.now - DAY * 5:
                    deal_id = deal.id if t > deal.created_at else None
                    self.add_act(
                        "email", "outbound", org, t.replace(microsecond=0), deal.person_id, deal_id
                    )
                    t += DAY * self.rng.uniform(6, 9)
                self.add_act("email", "outbound", org, self.days_ago(1, 4), deal.person_id, deal.id)
            elif org in drifting:
                last = self.days_ago(25, 40)
                self.account_activity(org, last - DAY * 5, last)
            else:
                self.account_activity(org, self.now - DAY * 22, self.days_ago(2, 20))
                no_open = all(d.status != "open" for d in self.w.deals if d.org_id == org.id)
                if no_open and self.rng.random() < self.p.renewal_share:
                    self.open_deal(org, self.days_ago(10, 40), "renewal", (15, 90))
        self.w.planted["quiet_client"] = quiet.id
        self.w.planted["drifting_clients"] = [o.id for o in drifting]
        return {quiet.id, *(o.id for o in drifting)}

    def plant_deals(self, excluded: set[int]):
        old_enough = [o for o in self.w.orgs if o.id not in excluded]
        stale = self.rng.sample(
            [o for o in old_enough if o.created_at < self.now - DAY * 210], self.p.stale
        )
        past_due = self.rng.sample(
            [o for o in old_enough if o.created_at < self.now - DAY * 95 and o not in stale],
            self.p.past_due,
        )

        self.w.planted["stale_deals"] = []
        for org in stale:
            created = self.days_ago(90, 200)
            last_stage = self.between(created + DAY * 10, self.now - DAY * 45)
            last_act = self.between(last_stage, self.now - DAY * 35)
            deal = self.new_deal(
                org,
                created,
                "open",
                self.rng.randrange(1, len(self.p.stages)),
                self.w.today + DAY * self.rng.randint(10, 60),
                None,
            )
            self.stage_path(deal, last_stage)
            self.deal_activity(org, deal, created, last_act - DAY, final=last_act)
            self.w.planted["stale_deals"].append(deal.id)

        self.w.planted["past_due_deals"] = []
        for org in past_due:
            created = self.days_ago(40, 90)
            deal = self.new_deal(
                org,
                created,
                "open",
                self.rng.randrange(1, len(self.p.stages)),
                self.w.today - DAY * self.rng.randint(5, 40),
                None,
            )
            self.stage_path(deal, self.days_ago(2, 10))
            self.deal_activity(org, deal, created, self.now - DAY, final=self.days_ago(1, 8))
            self.w.planted["past_due_deals"].append(deal.id)

    def recent_leads(self):
        def lead(day: date) -> tuple[Org, Person]:
            at = self.business_moment(day)
            org = self.new_org(at)
            return org, self.new_person(org, at)

        for _ in range(self.p.recent_leads):
            org, person = lead(self.weekday_back(1, 18))
            self.respond(org, person, MINUTE * self.rng.randint(5, 45))
        self.w.planted["slow_leads"] = []
        for _ in range(self.p.slow):
            org, person = lead(self.weekday_back(4, 18))
            self.respond(org, person, HOUR * self.rng.uniform(4, 48))
            self.w.planted["slow_leads"].append(person.id)
        self.w.planted["waiting_leads"] = []
        for _ in range(self.p.waiting):
            org, person = lead(self.weekday_back(1, 3))
            self.w.planted["waiting_leads"].append(person.id)

    def plant_quality(self):
        """Data-quality problems for the readiness check (task 4.6). Runs last and touches only
        records older than 180 days, so every earlier step and every recent insight is unchanged."""
        old = self.now - DAY * 180
        people = [p for p in self.w.people if p.created_at < old and p.email]
        missing = self.rng.sample(people, round(len(people) * self.p.missing_email))
        for person in missing:
            person.email = None
        self.w.planted["missing_email"] = sorted(p.id for p in missing)
        self.w.planted["duplicates"] = []
        for person in self.rng.sample([p for p in people if p.email], self.p.duplicates):
            copy = Person(
                len(self.w.people) + 1,
                person.org_id,
                person.first,
                person.last,
                person.email,
                person.created_at + DAY * self.rng.uniform(1, 60),
                person.source,
            )
            self.w.people.append(copy)
            self.w.planted["duplicates"].append(copy.id)
        closed = {d.id for d in self.w.deals if d.status != "open"}
        acts = [a for a in self.w.acts if a.deal_id in closed and a.at < old]
        unlinked = self.rng.sample(acts, round(len(acts) * self.p.unlinked))
        for act in unlinked:
            act.deal_id = None
        self.w.planted["unlinked_activities"] = len(unlinked)
        self.w.planted["dormant"] = []
        for _ in range(self.p.dormant):
            org = self.new_org(self.days_ago(400, 1100))
            self.new_person(org, org.created_at)
            self.w.planted["dormant"].append(org.id)

    def build(self) -> World:
        self.make_owners()
        self.base()
        self.set_lifecycles()
        special = self.customers()
        self.plant_deals(special)
        self.recent_leads()
        self.set_lifecycles()
        self.plant_quality()
        self.w.acts.sort(key=lambda a: (a.at, a.org_id, a.kind, a.direction))
        for i, act in enumerate(self.w.acts, start=1):
            act.id = i
        latest = max(a.at for a in self.w.acts)
        if latest > self.now:
            raise RuntimeError("generated an activity in the future")
        return self.w


def build_world(profile: Profile, seed: int, today: date) -> World:
    return Builder(profile, seed, today).build()
