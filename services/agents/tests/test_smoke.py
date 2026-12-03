"""The live smoke test (5.1) never runs by accident: it needs the owner's flag and a key."""

import sys

import pytest

from scope_agents import smoke


def _run(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["smoke", *argv])
    return smoke.main()


def test_refuses_without_the_owner_flag(monkeypatch, capsys):
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "x")
    assert _run(monkeypatch) == 2
    assert "Refusing" in capsys.readouterr().out


def test_refuses_without_credentials(monkeypatch, capsys):
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK", raising=False)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    assert _run(monkeypatch, "--i-approve-spend") == 2
    assert "No Bedrock credentials" in capsys.readouterr().out


@pytest.mark.parametrize("cap", ["1.5", "100"])
def test_refuses_a_cap_above_one_dollar(monkeypatch, capsys, cap):
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "x")
    assert _run(monkeypatch, "--i-approve-spend", "--cap-usd", cap) == 2
    assert "above $1" in capsys.readouterr().out
