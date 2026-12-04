"""Offline tests for the Cerebras (GPT-OSS 120B) decision-model adapter.

The adapter reuses the Groq translation; these tests cover only what differs (request parameters,
pacing, 429s without a wait time, credentials, config) plus one end-to-end trial. No network.
"""
from __future__ import annotations

import json

import openai
import pytest

from test_groq_provider import _task, completion, run_once, status_error, FakeClient
from whose_memory_wins.agent.providers import make_provider
from whose_memory_wins.agent.providers.cerebras_provider import CerebrasProvider
from whose_memory_wins.agent.providers.groq_provider import GroqProvider, RequestPacer
from whose_memory_wins.config import load_config, missing_credentials, validate_config
from whose_memory_wins.dataset import load_scenario
from whose_memory_wins.env import PROJECT_ROOT
from whose_memory_wins.experiments.ingestion import _mem0_llm_config
from whose_memory_wins.memory.mock_llm import CountingLLM
from whose_memory_wins.tools.definitions import TOOL_DEFINITIONS

CEREBRAS_CONFIG = PROJECT_ROOT / "configs" / "cerebras.yaml"


def provider(items, **kw) -> CerebrasProvider:
    return CerebrasProvider("gpt-oss-120b", "medium", 4096, 30, client=FakeClient(items), **kw)


class FakeClock:
    def __init__(self, times):
        self.times = list(times)
        self.slept = []

    def __call__(self):
        return self.times.pop(0)

    def sleep(self, s):
        self.slept.append(s)


# --- config -----------------------------------------------------------------------------
def test_cerebras_config_is_valid_and_builds_the_cerebras_provider():
    cfg = load_config(CEREBRAS_CONFIG)
    assert validate_config(cfg) == []
    dm = cfg["decision_model"]
    assert (dm["provider"], dm["model"], dm["effort"], dm["max_tokens"]) == ("cerebras", "gpt-oss-120b", "medium", 4096)
    p = make_provider(dm)                                       # no key needed to build a manifest
    assert isinstance(p, CerebrasProvider) and p.base_url == "https://api.cerebras.ai/v1"
    assert p.min_request_interval_s == 24.5
    st = p.settings()
    assert st["provider"] == "cerebras" and st["model"] == "gpt-oss-120b" and "false" in st["parallel_tool_calls"]


def test_cerebras_and_groq_configs_differ_only_where_intended():
    groq, cer = load_config(), load_config(CEREBRAS_CONFIG)
    for section in ("agent", "retrieval", "limits", "paths"):
        assert groq[section] == cer[section], section
    for key in ("effort", "max_tokens", "request_timeout_s"):
        assert groq["decision_model"][key] == cer["decision_model"][key], key


def test_negative_request_interval_is_rejected():
    cfg = load_config(CEREBRAS_CONFIG)
    cfg["decision_model"]["min_request_interval_s"] = -1
    assert any("min_request_interval_s" in e for e in validate_config(cfg))


def test_missing_cerebras_key_is_reported(monkeypatch):
    monkeypatch.delenv("CEREBRAS_API_KEY", raising=False)
    cfg = load_config(CEREBRAS_CONFIG)
    assert missing_credentials(cfg) == ["decision_model.provider=cerebras needs CEREBRAS_API_KEY",
                                        "ingestion_llm.provider=cerebras needs CEREBRAS_API_KEY"]
    monkeypatch.setenv("CEREBRAS_API_KEY", "test-key-not-real")
    assert missing_credentials(cfg) == []


def test_missing_key_raises_before_any_request(monkeypatch):
    monkeypatch.delenv("CEREBRAS_API_KEY", raising=False)
    p = CerebrasProvider("gpt-oss-120b", "medium", 4096, 30)
    from whose_memory_wins.agent.providers.base import PermanentProviderError
    with pytest.raises(PermanentProviderError, match="CEREBRAS_API_KEY"):
        p.create("s", [{"role": "user", "content": "x"}], [])


def test_ingestion_uses_cerebras_endpoint_and_never_puts_the_key_in_the_manifest(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "secret-test-value")
    cfg = load_config(CEREBRAS_CONFIG)
    for_manifest = _mem0_llm_config(cfg)
    for_store = _mem0_llm_config(cfg, with_secret=True)
    assert "secret-test-value" not in json.dumps(for_manifest)
    assert for_store["config"]["api_key"] == "secret-test-value"
    assert for_store["config"]["openai_base_url"] == "https://api.cerebras.ai/v1"
    assert for_store["config"]["model"] == "gpt-oss-120b" and for_store["config"]["is_reasoning_model"] is True


# --- requests ---------------------------------------------------------------------------
@pytest.mark.embeddings
def test_request_matches_groq_except_parallel_tool_calls(dev_fixture):
    s, _ = load_scenario("DEV-01")
    item = completion("request_approval", {**_task(s), "justification": "over threshold"})
    cer = provider([item])
    res, sim, ctx = run_once(cer, dev_fixture)
    assert res.status == "completed" and sim.terminal.tool == "request_approval"
    groq = GroqProvider("openai/gpt-oss-120b", "medium", 4096, 30, client=FakeClient([item]))
    run_once(groq, dev_fixture)
    c, g = cer.client.requests[0], groq.client.requests[0]
    assert c["parallel_tool_calls"] is False and "parallel_tool_calls" not in g
    assert c["model"] == "gpt-oss-120b"
    for key in ("messages", "tools", "tool_choice", "reasoning_effort", "max_completion_tokens"):
        assert c[key] == g[key], key                            # same prompt, tools and settings
    assert not {"temperature", "top_p", "seed"} & set(c)
    assert [f["function"]["name"] for f in c["tools"]] == [d["name"] for d in TOOL_DEFINITIONS]
    assert all("strict" not in f["function"] for f in c["tools"])


def test_no_parallel_tool_calls_param_without_tools():
    p = provider([completion(text="OK")])
    p.create("Reply OK.", [{"role": "user", "content": "Ping."}], [])
    assert "parallel_tool_calls" not in p.client.requests[0]


# --- pacing and rate limits ---------------------------------------------------------------
def test_pacer_spaces_requests():
    pacer, clock = RequestPacer(), FakeClock([0.0, 1.0, 13.0, 40.0])
    assert pacer.wait(13, clock, clock.sleep) == 0.0            # first request: no wait
    assert pacer.wait(13, clock, clock.sleep) == 12.0           # 1 s later: wait the remaining 12 s
    assert pacer.wait(13, clock, clock.sleep) == 0.0            # 27 s after the last start: no wait
    assert clock.slept == [12.0]
    assert RequestPacer().wait(0, clock, clock.sleep) == 0.0    # 0 disables pacing


def test_provider_paces_its_requests(monkeypatch):
    monkeypatch.setattr(CerebrasProvider, "pacer", RequestPacer())
    clock = FakeClock([100.0, 105.0, 113.0])
    p = provider([completion(text="a"), completion(text="b")], min_request_interval_s=13,
                 clock=clock, sleep=clock.sleep)
    p.create("s", [{"role": "user", "content": "x"}], [])
    p.create("s", [{"role": "user", "content": "x"}], [])
    assert clock.slept == [8.0]


@pytest.mark.embeddings
def test_429_without_retry_after_waits_one_minute(dev_fixture):
    s, _ = load_scenario("DEV-01")
    no_wait_info = status_error(openai.RateLimitError, 429, {"code": "request_quota_exceeded"},
                                message="Requests per minute limit exceeded")
    p = provider([no_wait_info, completion("request_approval", {**_task(s), "justification": "j"})])
    sleeps = []
    res, _, _ = run_once(p, dev_fixture, sleeps=sleeps)
    assert res.status == "completed" and sleeps == [60.0]


@pytest.mark.embeddings
def test_repeated_429s_stop_the_trial_as_rate_limited(dev_fixture):
    err = status_error(openai.RateLimitError, 429, {}, message="Tokens per day limit exceeded")
    p = provider([err] * 6)
    res, _, _ = run_once(p, dev_fixture, max_rate_limit_waits=5)
    assert res.status == "rate_limited" and "resume the run later" in res.error


@pytest.mark.embeddings
def test_bad_request_is_an_api_error_not_a_scored_outcome(dev_fixture):
    p = provider([status_error(openai.BadRequestError, 400, {"message": "something was wrong"})])
    res, _, _ = run_once(p, dev_fixture)
    assert res.status == "api_error" and len(p.client.requests) == 1


def test_counting_llm_paces_real_ingestion_calls():
    class Inner:
        def generate_response(self, *a, **k):
            return "{}"

    class Pacer:
        def __init__(self):
            self.waits = []

        def wait(self, s):
            self.waits.append(s)

    pacer = Pacer()
    llm = CountingLLM(Inner(), max_calls=5, min_interval_s=13, pacer=pacer)
    llm.generate_response([]), llm.generate_response([])
    assert llm.calls == 2 and pacer.waits == [13.0, 13.0]
