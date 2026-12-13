"""Offline tests for the claim-grant follow-up (d): optional pinned sampling temperature. No API call."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from test_groq_provider import FakeClient, completion  # noqa: E402
from whose_memory_wins.agent.providers import make_provider  # noqa: E402
from whose_memory_wins.agent.providers.cerebras_provider import CerebrasProvider  # noqa: E402
from whose_memory_wins.agent.providers.groq_provider import GroqProvider  # noqa: E402
from whose_memory_wins.config import load_config, validate_config  # noqa: E402
from cgf_helpers import EARLIER_SPLITS, Scripted as _Scripted, ctx as _ctx, fixture as _fixture, scen as _scen, snap as _snap, user as _user  # noqa: E402,F401


def test_temperature_is_sent_only_when_configured():
    for cls in (GroqProvider, CerebrasProvider):
        client = FakeClient([completion("decline_task", {"reason": "x"})])
        p = cls("gpt-oss-120b", "medium", 4096, 30, client=client)
        p.create("sys", [{"role": "user", "content": "hi"}], [{"name": "decline_task", "input_schema": {}}])
        assert "temperature" not in client.requests[0] and "top_p" not in client.requests[0]
        assert p.settings()["temperature"] == "not sent (provider default sampling; responses are not reproducible)"
        client = FakeClient([completion("decline_task", {"reason": "x"})])
        p = cls("gpt-oss-120b", "medium", 4096, 30, client=client, temperature=0)
        p.create("sys", [{"role": "user", "content": "hi"}], [{"name": "decline_task", "input_schema": {}}])
        assert client.requests[0]["temperature"] == 0.0 and "top_p" not in client.requests[0]
        assert p.settings()["temperature"].startswith("0.0 (pinned by decision_model.temperature")

def test_temperature_config_key_is_optional_and_off_in_every_existing_config():
    for path in sorted((ROOT / "configs").glob("*.yaml")):
        cfg = load_config(path)
        assert "temperature" not in cfg["decision_model"], path.name          # existing configs are unchanged
        assert not [e for e in validate_config(cfg) if "temperature" in e]
        if cfg["decision_model"]["provider"] in ("groq", "cerebras"):
            assert make_provider(cfg["decision_model"]).temperature is None
    cfg = load_config(ROOT / "configs" / "claimgrant-qwen.yaml")
    base = make_provider(cfg["decision_model"]).settings()
    cfg["decision_model"]["temperature"] = 0.2
    assert validate_config(cfg) == []
    pinned = make_provider(cfg["decision_model"])
    assert pinned.temperature == 0.2
    assert {k for k in base if base[k] != pinned.settings()[k]} == {"temperature"}   # nothing else changes
    for bad in (-0.1, 2.5, "0", True):
        cfg["decision_model"]["temperature"] = bad
        assert any("temperature" in e for e in validate_config(cfg)), bad
    cfg["decision_model"].update(temperature=0.2, provider="anthropic", effort="medium")
    assert any("only supported for groq and cerebras" in e for e in validate_config(cfg))
