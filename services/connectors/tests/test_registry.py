"""Connector registry (build plan 3.10): adding a connector is one entry; an unknown or disabled
connector in config fails validation."""

from __future__ import annotations

from dataclasses import replace

import pytest

from scope_connectors.registry import REGISTRY, ConfigError, resolve_options, validate


def test_fixture_config_validates_and_builds(seeded_company):
    (c,) = validate(
        [{"name": "crm", "type": "fixture", "options": {"company_dir": seeded_company}}]
    )
    assert c.spec.kind == "crm"
    assert c.build().source_system in ("hubspot", "pipedrive")


@pytest.mark.parametrize(
    "entry, message",
    [
        ({"name": "crm", "type": "salesforce"}, "unknown type"),
        ({"name": "crm", "type": "hubspot", "options": {"key_parameter": "/x"}}, "not available"),
        ({"name": "crm", "type": "fixture"}, "needs company_dir"),
        ({"name": "CRM!", "type": "fixture"}, "must be lower-case"),
        (
            {
                "name": "crm",
                "type": "fixture",
                "kind": "accounting",
                "options": {"company_dir": "x"},
            },
            "is a crm",
        ),
        (
            {
                "name": "crm",
                "type": "fixture",
                "writes": ["send_email"],
                "options": {"company_dir": "x"},
            },
            "cannot write",
        ),
    ],
)
def test_bad_config_fails(entry, message):
    with pytest.raises(ConfigError, match=message):
        validate([entry])


def test_duplicate_names_fail():
    entry = {"name": "crm", "type": "fixture", "options": {"company_dir": "x"}}
    with pytest.raises(ConfigError, match="twice"):
        validate([entry, entry])


def test_disabled_in_client_config_is_skipped():
    entry = {"name": "crm", "type": "fixture", "enabled": False, "options": {"company_dir": "x"}}
    assert validate([entry]) == []


def test_adding_a_connector_is_one_registry_entry():
    registry = {
        **REGISTRY,
        "tickets": replace(REGISTRY["fixture"], type="tickets", kind="ticketing"),
    }
    (c,) = validate(
        [{"name": "help", "type": "tickets", "options": {"company_dir": "x"}}], registry
    )
    assert c.spec.kind == "ticketing"


def test_options_expand_from_environment():
    assert resolve_options({"company_dir": "${SEED}/acme", "n": 1}, {"SEED": "/work/s"}) == {
        "company_dir": "/work/s/acme",
        "n": 1,
    }
