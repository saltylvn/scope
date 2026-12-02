"""The connector registry (build plan 3.10, design 7.1 plug-in point 1).

Each connector type is one `ConnectorSpec`: its `kind` (crm, accounting, ticketing, ...), what it
can read and write, whether it is ready to use, and how to build it from its options. A client's
configuration lists the connectors to run; sync builds them through `connectors_for`.

Adding a connector is one entry in `REGISTRY`. Nothing else in sync changes.

Foresight: `kind` lets Phase 9 add an accounting or ticketing source without the CRM-only
mapping assuming every source is a CRM. `enabled` lets a connector be merged before it is
trusted: HubSpot and Pipedrive are registered now but refuse configuration until Phase 9.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .base import ActionType, CrmConnector
from .fixture import FixtureConnector

Kind = Literal["crm", "accounting", "ticketing"]
NAME = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")


class ConfigError(ValueError):
    """A client's connector configuration cannot be used."""


@dataclass(frozen=True)
class ConnectorSpec:
    type: str
    kind: Kind
    description: str
    reads: tuple[str, ...]
    writes: tuple[ActionType, ...]
    enabled: bool
    required_options: tuple[str, ...]
    build: Callable[[Mapping[str, Any]], CrmConnector]


def _fixture(options: Mapping[str, Any]) -> CrmConnector:
    return FixtureConnector(Path(options["company_dir"]))


def _not_built(name: str) -> Callable[[Mapping[str, Any]], CrmConnector]:
    def build(options: Mapping[str, Any]) -> CrmConnector:
        raise ConfigError(f"the {name} connector is not built yet (build plan Phase 9)")

    return build


REGISTRY: dict[str, ConnectorSpec] = {
    spec.type: spec
    for spec in (
        ConnectorSpec(
            type="fixture",
            kind="crm",
            description="Seeded HubSpot- or Pipedrive-shaped files; the demo and every test",
            reads=("companies", "contacts", "deals", "activities", "owners"),
            writes=("create_task", "create_note", "update_deal"),
            enabled=True,
            required_options=("company_dir",),
            build=_fixture,
        ),
        ConnectorSpec(
            type="hubspot",
            kind="crm",
            description="HubSpot through a Service Key (Phase 9)",
            reads=("companies", "contacts", "deals", "activities", "owners"),
            writes=("create_task", "create_note", "update_deal"),
            enabled=False,
            required_options=("key_parameter",),
            build=_not_built("HubSpot"),
        ),
        ConnectorSpec(
            type="pipedrive",
            kind="crm",
            description="Pipedrive through an API token (Phase 9)",
            reads=("companies", "contacts", "deals", "activities", "owners"),
            writes=("create_task", "create_note", "update_deal"),
            enabled=False,
            required_options=("token_parameter",),
            build=_not_built("Pipedrive"),
        ),
    )
}


@dataclass(frozen=True)
class ConfiguredConnector:
    name: str
    spec: ConnectorSpec
    options: Mapping[str, Any]

    def build(self) -> CrmConnector:
        return self.spec.build(self.options)


def validate(
    config: list[Mapping[str, Any]], registry: Mapping[str, ConnectorSpec] = REGISTRY
) -> list[ConfiguredConnector]:
    """Check a client's connector list and return what sync should run. Entries marked
    `"enabled": false` in the client's config are skipped; anything wrong raises ConfigError."""
    out: list[ConfiguredConnector] = []
    seen: set[str] = set()
    for entry in config:
        name = entry.get("name", "")
        if not NAME.match(str(name)):
            raise ConfigError(f"connector name {name!r} must be lower-case letters, digits, - or _")
        if name in seen:
            raise ConfigError(f"connector {name!r} is listed twice")
        seen.add(name)
        ctype = entry.get("type")
        spec = registry.get(str(ctype))
        if spec is None:
            raise ConfigError(f"connector {name!r} has unknown type {ctype!r}")
        if not spec.enabled:
            raise ConfigError(f"connector type {ctype!r} is not available yet")
        if entry.get("kind", spec.kind) != spec.kind:
            raise ConfigError(f"connector {name!r} is a {spec.kind}, not a {entry['kind']}")
        options = dict(entry.get("options", {}))
        missing = [o for o in spec.required_options if not options.get(o)]
        if missing:
            raise ConfigError(f"connector {name!r} needs {', '.join(missing)}")
        unknown_writes = set(entry.get("writes", ())) - set(spec.writes)
        if unknown_writes:
            raise ConfigError(f"connector {name!r} cannot write {sorted(unknown_writes)}")
        if entry.get("enabled", True):
            out.append(ConfiguredConnector(name, spec, options))
    return out


def resolve_options(options: Mapping[str, Any], env: Mapping[str, str] | None = None) -> dict:
    """Expand `${VAR}` in string options from the environment (Lambda sets the paths)."""
    env = os.environ if env is None else env
    return {
        k: re.sub(r"\$\{(\w+)\}", lambda m: env[m.group(1)], v) if isinstance(v, str) else v
        for k, v in options.items()
    }
