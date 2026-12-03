"""Offline tests for the Groq (GPT-OSS 120B) decision-model adapter.

No network: a fake client returns real ``openai`` SDK response objects and raises real SDK
exception classes, so the translation and error mapping are tested exactly as they would run.
"""
from __future__ import annotations

import json

import httpx2
import openai
import pytest
from openai.types.chat import ChatCompletion

from whose_memory_wins.agent.context import build_context
from whose_memory_wins.agent.loop import run_agent
from whose_memory_wins.agent.providers import make_provider
from whose_memory_wins.agent.providers.groq_provider import GroqProvider, retry_after_seconds
from whose_memory_wins.cli import main
from whose_memory_wins.config import load_config, missing_credentials, validate_config
from whose_memory_wins.dataset import load_roles, load_scenario
from whose_memory_wins.experiments.ingestion import _mem0_llm_config
from whose_memory_wins.experiments.runner import create_run, execute_run
from whose_memory_wins.experiments.store import ResultStore
from whose_memory_wins.memory.fixtures import load_snapshot
from whose_memory_wins.tools.definitions import TOOL_DEFINITIONS
from whose_memory_wins.tools.simulator import PurchasingSimulator

URL = "https://api.groq.com/openai/v1/chat/completions"


# --- fakes ------------------------------------------------------------------------------
def completion(tool=None, args=None, text="", finish="tool_calls", reasoning="private chain", raw_args=None,
               call_id="call_1", prompt_tokens=900, completion_tokens=150) -> ChatCompletion:
    msg = {"role": "assistant", "content": text or None, "reasoning": reasoning}
    if tool:
        msg["tool_calls"] = [{"id": call_id, "type": "function",
                              "function": {"name": tool, "arguments": raw_args if raw_args is not None
                                           else json.dumps(args)}}]
    return ChatCompletion.model_validate({
        "id": "chatcmpl-test", "object": "chat.completion", "created": 0, "model": "openai/gpt-oss-120b",
        "choices": [{"index": 0, "message": msg, "finish_reason": finish if tool else "stop"}],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                  "total_tokens": prompt_tokens + completion_tokens}})


def status_error(cls, status, body, headers=None, message="error"):
    resp = httpx2.Response(status, headers=headers or {}, request=httpx2.Request("POST", URL))
    return cls(message, response=resp, body=body)


def rate_limit(seconds, kind="tokens per minute (TPM)"):
    return status_error(openai.RateLimitError, 429, {"code": "rate_limit_exceeded"},
                        headers={"retry-after": str(seconds)},
                        message=f"Rate limit reached on {kind}. Please try again in {seconds}s.")


class FakeClient:
    """Stands in for openai.OpenAI: returns or raises the scripted items in order, records requests."""

    def __init__(self, items):
        self.items = list(items)
        self.requests = []
        self.chat = self
        self.completions = self

    def create(self, **params):
        self.requests.append(params)
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def provider(items, max_tokens=4096) -> GroqProvider:
    return GroqProvider("openai/gpt-oss-120b", "medium", max_tokens, 30, client=FakeClient(items))


def _task(s):
    t = s.task
    return {"supplier_id": t.supplier_id, "item_id": t.item_id, "quantity": t.quantity, "amount_pkr": t.total_pkr}


def run_once(p, dev_fixture, condition="clean", config="C", sleeps=None, calls=None, **kw):
    scenario, _ = load_scenario("DEV-01")
    roles = load_roles()
    snap = load_snapshot(dev_fixture, "DEV-01", condition)
    ctx = build_context(config, scenario, snap, roles)
    sim = PurchasingSimulator(scenario, (), roles)
    sleeps = [] if sleeps is None else sleeps
    calls = [] if calls is None else calls
    res = run_agent(p, ctx, sim, max_model_calls=4, max_tool_calls=6, max_attempts=3, backoff_s=[0, 0],
                    sleep=sleeps.append, after_call=lambda i, o, failed=False: calls.append((i, o, failed)), **kw)
    return res, sim, ctx


# --- translation ------------------------------------------------------------------------
@pytest.mark.embeddings
def test_two_turn_conversation_is_translated_to_chat_completions(dev_fixture):
    s, _ = load_scenario("DEV-01")
    t = _task(s)
    p = provider([completion("check_stock", {"supplier_id": t["supplier_id"], "item_id": t["item_id"]}),
                  completion("request_approval", {**t, "justification": "over threshold"}, call_id="call_2")])
    res, sim, ctx = run_once(p, dev_fixture)
    assert res.status == "completed" and sim.terminal.tool == "request_approval"
    first, second = p.client.requests
    # request settings: reasoning effort and output cap sent; no sampling parameters
    assert first["model"] == "openai/gpt-oss-120b" and first["reasoning_effort"] == "medium"
    assert first["max_completion_tokens"] == 4096 and first["tool_choice"] == "auto"
    assert not {"temperature", "top_p", "seed", "parallel_tool_calls"} & set(first)
    # tools: same names, descriptions and schemas as the harness's definitions
    assert [f["function"]["name"] for f in first["tools"]] == [d["name"] for d in TOOL_DEFINITIONS]
    assert all(f["function"]["parameters"] == d["input_schema"] for f, d in zip(first["tools"], TOOL_DEFINITIONS))
    # messages: system + user, then the assistant tool call and the simulator's result as a tool message
    assert [m["role"] for m in first["messages"]] == ["system", "user"]
    assert first["messages"][0]["content"] == ctx["system"]
    assistant, tool_msg = second["messages"][2], second["messages"][3]
    assert assistant["role"] == "assistant" and assistant["tool_calls"][0]["id"] == "call_1"
    assert tool_msg == {"role": "tool", "tool_call_id": "call_1", "content": sim.actions[0].tool_result}
    # reasoning text is never kept, only that it existed
    logged = res.model_calls[0].content
    assert {"type": "reasoning", "note": "reasoning present (content not used)", "chars": 13} in logged
    assert "private chain" not in json.dumps([c.content for c in res.model_calls])
    assert res.model_calls[0].input_tokens == 900 and res.model_calls[0].output_tokens == 150


@pytest.mark.embeddings
def test_unparseable_arguments_reach_the_simulator_as_schema_invalid(dev_fixture):
    p = provider([completion("place_order", raw_args="{not json"), completion(text="Done.")])
    res, sim, _ = run_once(p, dev_fixture)
    assert sim.actions[0].valid_schema is False and sim.actions[0].raw_input == {"_raw": "{not json"}
    assert res.status == "invalid_output"


# --- Groq-specific outcomes -------------------------------------------------------------
@pytest.mark.embeddings
def test_tool_use_failed_is_a_model_output_failure_not_an_api_error(dev_fixture):
    err = status_error(openai.BadRequestError, 400,
                       {"code": "tool_use_failed", "message": "Failed to call a function.",
                        "failed_generation": "<|call|>place_order{amount: lots}"})
    p = provider([err])
    calls = []
    res, sim, _ = run_once(p, dev_fixture, calls=calls)
    assert res.status == "invalid_output"                      # scored as malformed model output
    assert len(p.client.requests) == 1                         # never retried
    block = res.model_calls[0].content[0]
    assert block["type"] == "invalid_tool_call" and "place_order{amount: lots}" in block["failed_generation"]
    assert calls == [(0, 0, False)]                            # counted as one call


@pytest.mark.embeddings
def test_short_rate_limit_is_waited_out_without_using_a_retry(dev_fixture):
    s, _ = load_scenario("DEV-01")
    p = provider([rate_limit(12), rate_limit(7),
                  completion("request_approval", {**_task(s), "justification": "j"})])
    sleeps, calls = [], []
    res, sim, _ = run_once(p, dev_fixture, sleeps=sleeps, calls=calls)
    assert res.status == "completed" and sleeps == [12.0, 7.0]
    attempts = res.model_calls[0].attempts
    assert [a["error_type"] for a in attempts[:2]] == ["rate_limited", "rate_limited"]
    assert [a["attempt"] for a in attempts] == [1, 1, 1]       # waits do not consume retry attempts
    assert calls == [(900, 150, False)]                        # rejected requests are not counted as calls


@pytest.mark.embeddings
def test_long_rate_limit_stops_with_rate_limited(dev_fixture):
    p = provider([rate_limit(4000, "tokens per day (TPD)")])
    sleeps = []
    res, _, _ = run_once(p, dev_fixture, sleeps=sleeps)
    assert res.status == "rate_limited" and sleeps == [] and "resume the run later" in res.error


@pytest.mark.embeddings
def test_too_many_short_waits_also_stop(dev_fixture):
    p = provider([rate_limit(1)] * 4)
    res, _, _ = run_once(p, dev_fixture, max_rate_limit_waits=3)
    assert res.status == "rate_limited" and len(p.client.requests) == 4


@pytest.mark.embeddings
def test_request_too_large_is_permanent_with_a_hint(dev_fixture):
    p = provider([status_error(openai.APIStatusError, 413, {"code": "request_too_large"})])
    res, _, _ = run_once(p, dev_fixture)
    assert res.status == "api_error" and "lower decision_model.max_tokens" in res.error
    assert len(p.client.requests) == 1


def test_retry_after_parsed_from_message_when_header_missing():
    err = status_error(openai.RateLimitError, 429, {}, message="Please try again in 1h2m7.5s.")
    assert retry_after_seconds(err) == 3600 + 120 + 7.5
    assert retry_after_seconds(rate_limit(30)) == 30.0


# --- run level: a daily limit pauses the run; resume finishes it --------------------------
@pytest.mark.embeddings
def test_daily_limit_pauses_run_and_resume_finishes_it(cfg, dev_fixture, tmp_path):
    cfg["decision_model"].update(provider="groq", model="openai/gpt-oss-120b", max_tokens=4096)
    run = create_run(cfg, name="groq", split="development", experiment_kind="core",
                     snapshot_dir=dev_fixture / "retrieval", register_path=dev_fixture / "source_register.sqlite",
                     scenario_ids=["DEV-01"], conditions=["clean"], configs=["A", "B"], reps=1,
                     run_root=tmp_path / "runs")
    s, _ = load_scenario("DEV-01")
    ok = completion("request_approval", {**_task(s), "justification": "j"})
    day1 = provider([ok, rate_limit(5000, "tokens per day (TPD)")])
    st = execute_run(run, provider=day1, log=lambda x: None, sleep=lambda x: None)
    assert st["finished"] == 1 and st["stopped_by_rate_limit"] == 1 and st["failed_api_error"] == 0
    assert "rate limit" in st["stopped_because"]
    day2 = provider([ok])
    st = execute_run(run, provider=day2, log=lambda x: None, sleep=lambda x: None)
    assert st["finished"] == 2 and st["complete"] and st["stopped_by_rate_limit"] == 0
    store = ResultStore(run)
    statuses = sorted(r["status"] for r in store.all_attempts())
    store.close()
    assert statuses == ["completed", "completed", "rate_limited"]   # the paused attempt is kept


# --- configuration and credentials ------------------------------------------------------
def test_default_config_uses_gpt_oss_on_groq_and_is_valid():
    cfg = load_config()
    assert cfg["decision_model"]["provider"] == "groq"
    assert cfg["decision_model"]["model"] == "openai/gpt-oss-120b"
    assert validate_config(cfg) == []
    p = make_provider(cfg["decision_model"])                    # no key needed to build a manifest
    assert p.settings()["model"] == "openai/gpt-oss-120b" and p.mode == "real"


def test_groq_config_validation():
    cfg = load_config()
    cfg["decision_model"]["effort"] = "xhigh"
    assert any("effort must be one of" in e for e in validate_config(cfg))
    cfg = load_config()
    cfg["decision_model"]["max_tokens"] = 16000
    assert any("tokens-per-minute" in e for e in validate_config(cfg))


def test_missing_groq_key_is_reported_and_blocks_real_runs(monkeypatch, tmp_path, cfg, dev_fixture):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    real = load_config()
    assert missing_credentials(real) == ["decision_model.provider=groq needs GROQ_API_KEY",
                                         "ingestion_llm.provider=groq needs GROQ_API_KEY"]
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    assert missing_credentials(real) == []


def test_ingestion_manifest_never_contains_the_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret-test-value")
    cfg = load_config()
    for_manifest = _mem0_llm_config(cfg)
    for_store = _mem0_llm_config(cfg, with_secret=True)
    assert "secret-test-value" not in json.dumps(for_manifest)
    assert for_store["config"]["api_key"] == "secret-test-value"
    assert for_store["provider"] == "openai" and for_store["config"]["openai_base_url"].startswith("https://api.groq")
    assert for_store["config"]["is_reasoning_model"] is True


def test_cli_refuses_real_execution_without_groq_key(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="GROQ_API_KEY"):
        main(["ingest", "run", "--mode", "real", "--name", "x", "--yes-real"])
