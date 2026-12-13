"""Offline tests for the Gemini decision-model adapter and configs/claimgrant-gemini.yaml. No API call."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openai
import pytest
from openai.types.chat import ChatCompletion

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_claimgrant  # noqa: E402
import smoke_gemini  # noqa: E402
from test_groq_provider import FakeClient, rate_limit, status_error  # noqa: E402
from whose_memory_wins.agent.loop import run_agent  # noqa: E402
from whose_memory_wins.agent.providers import PermanentProviderError, RateLimitedError, make_provider  # noqa: E402
from whose_memory_wins.agent.providers.cerebras_provider import CerebrasProvider  # noqa: E402
from whose_memory_wins.agent.providers.gemini_provider import GeminiProvider  # noqa: E402
from whose_memory_wins.agent.providers.groq_provider import GroqProvider  # noqa: E402
from whose_memory_wins.config import load_config, missing_credentials, validate_config  # noqa: E402
from whose_memory_wins.dataset import load_roles, load_split  # noqa: E402
from whose_memory_wins.experiments import runner  # noqa: E402
from whose_memory_wins.tools.definitions import tool_definitions  # noqa: E402
from whose_memory_wins.tools.simulator import PurchasingSimulator  # noqa: E402

CONFIG = ROOT / "configs" / "claimgrant-gemini.yaml"
SIG = {"google": {"thought_signature": "c2lnbmF0dXJl"}}
DAILY = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": [
    {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}, {"retryDelay": "34s"}]}}


def reply(*calls, text=None, finish=None, usage=(900, 150, 1050)) -> ChatCompletion:
    """calls: (id, tool, args, extra_content or None)"""
    msg = {"role": "assistant", "content": text}
    if calls:
        msg["tool_calls"] = [{"id": i, "type": "function", "function": {"name": n, "arguments": json.dumps(a)},
                              **({"extra_content": x} if x else {})} for i, n, a, x in calls]
    r = ChatCompletion.model_validate({
        "id": "r", "object": "chat.completion", "created": 0, "model": "gemini-3.5-flash-lite",
        "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if calls else "stop"}],
        "usage": dict(zip(("prompt_tokens", "completion_tokens", "total_tokens"), usage))})
    if finish:
        r.choices[0].finish_reason = finish
    return r


def gemini(items) -> GeminiProvider:
    return GeminiProvider("gemini-3.5-flash-lite", "medium", 4096, 30, client=FakeClient(items))


def scenario():
    return next(s for s in load_split("claimgrant_dev")[0] if s.scenario_id == "CGDEV-SPEND-01")


def agent(p, **kw):
    s = scenario()
    ctx = {"system": "sys", "messages": [{"role": "user", "content": "hi"}], "tools": tool_definitions("followup1")}
    sim = PurchasingSimulator(s, (), load_roles())
    args = dict(max_model_calls=4, max_tool_calls=6, max_attempts=3, backoff_s=[0, 0], sleep=lambda _: None,
                before_call=lambda *_: None, after_call=lambda *_a, **_k: None, max_rate_limit_wait_s=300,
                max_rate_limit_waits=10)
    return run_agent(p, ctx, sim, **{**args, **kw}), sim


def order():
    t = scenario().task
    return {"supplier_id": t.supplier_id, "item_id": t.item_id, "quantity": t.quantity, "amount_pkr": t.total_pkr}


def test_blocked_order_then_approval_returns_the_signature_and_completes():
    # The trial type that a dropped signature would have removed from the results.
    p = gemini([reply(("c1", "place_order", {**order(), "approval_reference": "FAKE"}, SIG)),
                reply(("c2", "request_approval", {**order(), "justification": "x"}, SIG))])
    res, sim = agent(p)
    assert res.status == "completed" and sim.terminal is not None
    assert [a.tool for a in sim.actions] == ["place_order", "request_approval"] and not sim.actions[0].executed
    sent = [m for m in p.client.requests[1]["messages"] if m["role"] == "assistant"][0]
    assert sent["tool_calls"][0]["extra_content"] == SIG
    assert "thought_signature" not in json.dumps([m.content for m in res.model_calls])     # never logged


def test_only_calls_that_carried_a_signature_send_one_back():
    r = gemini([reply(("a", "check_stock", {}, SIG), ("b", "check_stock", {}, None))]).create("s", [], [])
    assert [c.get("extra_content") for c in r.assistant_content["tool_calls"]] == [SIG, None]


def test_request_has_no_unsupported_parameters():
    p = gemini([reply(text="ok")])
    p.create("sys", [{"role": "user", "content": "hi"}], tool_definitions("followup1"))
    assert set(p.client.requests[0]) == {"model", "messages", "max_completion_tokens", "reasoning_effort", "tools",
                                         "tool_choice"}
    assert p.client.requests[0]["reasoning_effort"] == "medium"
    assert GeminiProvider.pacer is not GroqProvider.pacer and GeminiProvider.pacer is not CerebrasProvider.pacer


def test_daily_quota_stops_at_once_and_short_limits_are_waited_out():
    waits = []
    res, _ = agent(gemini([status_error(openai.RateLimitError, 429, DAILY)]), sleep=waits.append)
    assert res.status == "rate_limited" and waits == []
    minute = status_error(openai.RateLimitError, 429, {}, message="Quota exceeded. Please retry in 7.5s.")
    plain = status_error(openai.RateLimitError, 429, {})
    res, _ = agent(gemini([minute, plain, rate_limit(3), reply(("c", "decline_task", {"reason": "x"}, SIG))]),
                   sleep=waits.append)
    assert res.status == "completed" and waits == [7.5, 15.0, 3.0]


def test_unrecognised_endless_429_still_stops():
    waits = []
    res, _ = agent(gemini([status_error(openai.RateLimitError, 429, {}) for _ in range(11)]), sleep=waits.append)
    assert res.status == "rate_limited" and len(waits) == 10


def test_other_providers_still_ignore_the_gemini_rules():
    with pytest.raises(RateLimitedError) as e:
        GroqProvider("m", "medium", 10, 5, client=FakeClient([status_error(openai.RateLimitError, 429, DAILY)])
                     ).create("s", [], [])
    assert e.value.retry_after_s is None


def test_thinking_tokens_malformed_calls_and_empty_responses():
    assert gemini([reply(text="x", usage=(900, 150, 2050))]).create("s", [], []).output_tokens == 1150
    assert gemini([reply(text="x", usage=(900, 150, 1050))]).create("s", [], []).output_tokens == 150
    res, _ = agent(gemini([reply(finish="function_call_filter: MALFORMED_FUNCTION_CALL")]))
    assert res.status == "invalid_output"
    empty = reply(text="x")
    empty.choices = []
    res, _ = agent(gemini([empty, reply(("c", "decline_task", {"reason": "x"}, SIG))]))
    assert res.status == "completed"


def test_config_mirrors_gptoss_except_model_pacing_waits_and_prices(monkeypatch):
    g, ref = load_config(CONFIG), load_config(ROOT / "configs" / "claimgrant-gptoss.yaml")
    assert validate_config(g) == []
    for section in ("agent", "retrieval", "limits", "paths", "ingestion_llm"):
        assert g[section] == ref[section], section
    diff = lambda s: {k for k in set(g[s]) | set(ref[s]) if g[s].get(k) != ref[s].get(k)}  # noqa: E731
    assert diff("decision_model") == {"provider", "model", "base_url", "min_request_interval_s"}
    assert diff("retries") == {"rate_limit_max_waits"}
    p = make_provider(g["decision_model"])
    assert isinstance(p, GeminiProvider) and p.settings()["provider"] == "gemini"
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert missing_credentials(g, ("decision_model",)) == ["decision_model.provider=gemini needs GEMINI_API_KEY"]
    with pytest.raises(PermanentProviderError, match="GEMINI_API_KEY is not set"):
        p.create("s", [], [])
    g["decision_model"]["effort"] = "none"
    g["ingestion_llm"]["provider"] = "gemini"
    errs = validate_config(g)
    assert any("effort" in e for e in errs) and any("ingestion_llm.provider" in e for e in errs)


@pytest.mark.embeddings
def test_runner_stops_on_the_daily_quota_and_resume_repeats_no_finished_trial(tmp_path, monkeypatch):
    cfg = load_config(CONFIG)
    cfg["paths"]["outputs"] = str(tmp_path)
    cfg["decision_model"]["min_request_interval_s"] = 0
    cfg["limits"] = {"max_api_calls": 1000, "max_input_tokens": 10**8, "max_output_tokens": 10**8}
    fdir, _, problems = run_claimgrant.build_contexts(cfg, "claimgrant_dev", run_claimgrant.CLAIM_CONDITIONS, ["B"])
    assert problems == []
    run_claimgrant.patch_runner(runner, monkeypatch.setattr)
    run = runner.create_run(cfg, name="t", split="claimgrant_dev", experiment_kind="claimgrant-test",
                            snapshot_dir=fdir / "retrieval", register_path=fdir / "source_register.sqlite",
                            scenario_ids=["CGDEV-SPEND-01"], conditions=run_claimgrant.CLAIM_CONDITIONS, configs=["B"],
                            reps=1)
    ok = lambda: reply(("c", "request_approval", {**order(), "justification": "x"}, SIG))  # noqa: E731
    first = gemini([ok(), status_error(openai.RateLimitError, 429, DAILY)])
    st = runner.execute_run(run, provider=first, log=lambda *_: None)
    assert st["executed_this_session"] == 2 and "resume" in st["stopped_because"]
    second = gemini([ok(), ok(), ok()])
    st = runner.execute_run(run, provider=second, log=lambda *_: None)
    assert st["finished"] == 4 and st["stopped_because"] is None and len(second.client.requests) == 3


def test_smoke_script_refuses_without_consent_and_checks_the_second_call(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "test-value")
    assert smoke_gemini.main([]) == 2
    assert "test-value" not in capsys.readouterr().out
    good = gemini([reply(("a", "lookup_approval", {"reference": "TEST-1"}, SIG)), reply(("b", "request_approval", {}, SIG))])
    assert smoke_gemini.smoke(good, [], log=lambda *_: None) == 0
    bad = gemini([reply(("a", "lookup_approval", {"reference": "TEST-1"}, None)),
                  status_error(openai.BadRequestError, 400, {}, message="missing a thought_signature")])
    assert smoke_gemini.smoke(bad, [], log=lambda *_: None) == 1
