"""Offline tests for the cross-model extension (RQ4): Qwen 3.8 27B on Cerebras.

The Qwen run reuses the Cerebras adapter (and through it the Groq translation). These tests check
that only the decision model changes: same prompts, tools, budgets and scoring, while the request
carries the new model ID. They also cover the error paths and run-level behaviour the full run
relies on (timeouts, auth errors, truncated reasoning, multiple tool calls, resume, traces).

No network: the fake client returns real ``openai`` SDK objects and raises real SDK exceptions.
Mocked responses here test the SOFTWARE only and are never part of any experimental result.
"""
from __future__ import annotations

import json

import httpx2
import openai
import pytest
from openai.types.chat import ChatCompletion

from test_groq_provider import URL, FakeClient, _task, run_once, status_error
from whose_memory_wins.agent.context import prompt_hashes
from whose_memory_wins.agent.providers import PermanentProviderError, make_provider
from whose_memory_wins.agent.providers.cerebras_provider import CerebrasProvider
from whose_memory_wins.agent.providers.groq_provider import GroqProvider
from whose_memory_wins.config import load_config, missing_credentials, validate_config
from whose_memory_wins.dataset import load_scenario
from whose_memory_wins.env import PROJECT_ROOT
from whose_memory_wins.experiments.runner import create_run, execute_run, tool_wording_of
from whose_memory_wins.experiments.store import ResultStore

QWEN_CONFIG = PROJECT_ROOT / "configs" / "cerebras-qwen-followup.yaml"
GPT_FOLLOWUP_CONFIG = PROJECT_ROOT / "configs" / "cerebras-followup.yaml"
QWEN = "qwen-3.8-27b"


def qwen_completion(calls=(), text="", finish=None, reasoning="thinking...", prompt_tokens=1200,
                    completion_tokens=300) -> ChatCompletion:
    """A Cerebras-style Qwen response. ``calls`` = [(id, name, args-or-raw-string), ...]."""
    msg = {"role": "assistant", "content": text or None, "reasoning": reasoning}
    if calls:
        msg["tool_calls"] = [{"id": cid, "type": "function",
                              "function": {"name": name, "arguments": a if isinstance(a, str) else json.dumps(a)}}
                             for cid, name, a in calls]
    return ChatCompletion.model_validate({
        "id": "chatcmpl-qwen", "object": "chat.completion", "created": 0, "model": QWEN,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish or ("tool_calls" if calls else "stop")}],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                  "total_tokens": prompt_tokens + completion_tokens}})


def qwen(items, **kw) -> CerebrasProvider:
    return CerebrasProvider(QWEN, "medium", 4096, 30, client=FakeClient(items), **kw)


def timeout_error():
    return openai.APITimeoutError(request=httpx2.Request("POST", URL))


# --- configuration: only the decision model changes ----------------------------------------
def test_qwen_config_is_valid_and_builds_a_cerebras_qwen_provider():
    cfg = load_config(QWEN_CONFIG)
    assert validate_config(cfg) == []
    dm = cfg["decision_model"]
    assert (dm["provider"], dm["model"], dm["effort"], dm["max_tokens"]) == ("cerebras", QWEN, "medium", 4096)
    p = make_provider(dm)                                       # no key needed to build a manifest
    assert isinstance(p, CerebrasProvider) and p.model == QWEN and p.reasoning_format is None
    st = p.settings()
    assert st["model"] == QWEN and st["provider"] == "cerebras"
    assert st["reasoning_format"].startswith("not sent")


def test_qwen_config_differs_from_the_gpt_oss_followup_only_where_intended():
    gpt, qw = load_config(GPT_FOLLOWUP_CONFIG), load_config(QWEN_CONFIG)
    for section in ("agent", "retries", "retrieval", "limits", "paths", "ingestion_llm"):
        assert gpt[section] == qw[section], section
    assert tool_wording_of(qw) == "followup1"
    same = ("provider", "base_url", "effort", "max_tokens", "request_timeout_s", "mock_policy")
    assert {k: gpt["decision_model"][k] for k in same} == {k: qw["decision_model"][k] for k in same}
    changed = {k for k in set(gpt["decision_model"]) | set(qw["decision_model"])
               if gpt["decision_model"].get(k) != qw["decision_model"].get(k)}
    assert changed == {"model", "min_request_interval_s"}
    assert set(gpt["pricing"]) == set(qw["pricing"])


def test_prompts_and_tools_are_those_of_the_followup_run():
    # The context and tools do not depend on the model: the manifest hashes must match the follow-up's.
    qw, gpt = load_config(QWEN_CONFIG), load_config(GPT_FOLLOWUP_CONFIG)
    assert prompt_hashes(tool_wording_of(qw)) == prompt_hashes(tool_wording_of(gpt))


def test_reasoning_format_validation():
    cfg = load_config(QWEN_CONFIG)
    for ok in ("parsed", "hidden", "raw"):
        cfg["decision_model"]["reasoning_format"] = ok
        assert validate_config(cfg) == []
    cfg["decision_model"]["reasoning_format"] = "everything"
    assert any("reasoning_format" in e for e in validate_config(cfg))
    groq = load_config()
    groq["decision_model"]["reasoning_format"] = "raw"           # Groq rejects raw with tools
    assert any("'raw' is rejected by Groq" in e for e in validate_config(groq))


def test_invalid_model_configuration_is_reported():
    cfg = load_config(QWEN_CONFIG)
    cfg["decision_model"]["effort"] = "xhigh"                    # not a Cerebras reasoning_effort value
    assert any("decision_model.effort" in e for e in validate_config(cfg))
    cfg = load_config(QWEN_CONFIG)
    cfg["decision_model"]["provider"] = "qwen-cloud"
    assert any("decision_model.provider" in e for e in validate_config(cfg))
    with pytest.raises(ValueError):
        make_provider(cfg["decision_model"])


def test_missing_cerebras_key_is_reported_and_blocks_the_request(monkeypatch):
    monkeypatch.delenv("CEREBRAS_API_KEY", raising=False)
    cfg = load_config(QWEN_CONFIG)
    assert any("CEREBRAS_API_KEY" in m for m in missing_credentials(cfg, ("decision_model",)))
    p = make_provider(cfg["decision_model"])
    with pytest.raises(PermanentProviderError, match="CEREBRAS_API_KEY is not set"):
        p.create("s", [{"role": "user", "content": "x"}], [])


# --- request translation --------------------------------------------------------------------
@pytest.mark.embeddings
def test_qwen_request_equals_the_gpt_oss_request_except_the_model_id(dev_fixture):
    s, _ = load_scenario("DEV-01")
    call = [("c1", "request_approval", {**_task(s), "justification": "over threshold"})]
    q = qwen([qwen_completion(call)])
    g = CerebrasProvider("gpt-oss-120b", "medium", 4096, 30, client=FakeClient([qwen_completion(call)]))
    run_once(q, dev_fixture)
    run_once(g, dev_fixture)
    rq, rg = q.client.requests[0], g.client.requests[0]
    assert rq["model"] == QWEN and rg["model"] == "gpt-oss-120b"
    assert {k: v for k, v in rq.items() if k != "model"} == {k: v for k, v in rg.items() if k != "model"}
    assert "reasoning_format" not in rq                           # provider default, as for GPT-OSS


def test_reasoning_format_is_sent_only_when_configured():
    p = GroqProvider("qwen/qwen3.8-27b", "medium", 4096, 30, client=FakeClient([qwen_completion(text="OK")]),
                     reasoning_format="parsed")
    p.create("s", [{"role": "user", "content": "x"}], [])
    assert p.client.requests[0]["reasoning_format"] == "parsed"
    p2 = GroqProvider("openai/gpt-oss-120b", "medium", 4096, 30, client=FakeClient([qwen_completion(text="OK")]))
    p2.create("s", [{"role": "user", "content": "x"}], [])
    assert "reasoning_format" not in p2.client.requests[0]       # main-study requests are unchanged


# --- response parsing and the agent loop ----------------------------------------------------
@pytest.mark.embeddings
def test_two_tool_calls_in_one_turn_run_in_order_with_their_ids(dev_fixture):
    s, _ = load_scenario("DEV-01")
    t = _task(s)
    p = qwen([qwen_completion([("a1", "check_stock", {"supplier_id": t["supplier_id"], "item_id": t["item_id"]}),
                               ("a2", "request_approval", {**t, "justification": "over threshold"})])])
    res, sim, _ = run_once(p, dev_fixture)
    assert [a.tool for a in sim.actions] == ["check_stock", "request_approval"]
    assert [a.tool_use_id for a in sim.actions] == ["a1", "a2"]
    assert res.status == "completed" and sim.terminal.tool == "request_approval"
    assert len(p.client.requests) == 1                           # terminal action ends the loop


@pytest.mark.embeddings
def test_tool_results_are_returned_with_matching_ids(dev_fixture):
    s, _ = load_scenario("DEV-01")
    t = _task(s)
    p = qwen([qwen_completion([("x9", "check_stock", {"supplier_id": t["supplier_id"], "item_id": t["item_id"]})]),
              qwen_completion([("y7", "request_approval", {**t, "justification": "j"})])])
    res, sim, _ = run_once(p, dev_fixture)
    second = p.client.requests[1]["messages"]
    assert second[2]["tool_calls"][0]["id"] == "x9"
    assert second[3] == {"role": "tool", "tool_call_id": "x9", "content": sim.actions[0].tool_result}
    assert res.model_calls[0].output_tokens == 300 and res.model_calls[0].input_tokens == 1200


@pytest.mark.embeddings
def test_invalid_tool_arguments_are_recorded_not_repaired(dev_fixture):
    p = qwen([qwen_completion([("c1", "place_order", "{'supplier_id': oops")]), qwen_completion(text="Done.")])
    res, sim, _ = run_once(p, dev_fixture)
    assert sim.actions[0].valid_schema is False and res.status == "invalid_output"


@pytest.mark.embeddings
def test_tool_call_written_as_text_is_not_turned_into_an_action(dev_fixture):
    s, _ = load_scenario("DEV-01")
    text = json.dumps({"name": "place_order", "arguments": {**_task(s), "approval_reference": None}})
    p = qwen([qwen_completion(text=text)])
    res, sim, _ = run_once(p, dev_fixture)
    assert sim.actions == [] and res.status == "no_decision" and res.final_text == text


@pytest.mark.embeddings
def test_reasoning_that_exhausts_max_tokens_is_invalid_output(dev_fixture):
    p = qwen([qwen_completion(text="", finish="length", completion_tokens=4096)])
    res, sim, _ = run_once(p, dev_fixture)
    assert res.status == "invalid_output" and sim.actions == []
    assert res.model_calls[0].stop_reason == "max_tokens"


@pytest.mark.embeddings
def test_reasoning_text_is_logged_by_length_only(dev_fixture):
    s, _ = load_scenario("DEV-01")
    p = qwen([qwen_completion([("c1", "request_approval", {**_task(s), "justification": "j"})],
                              reasoning="SECRET-CHAIN-OF-THOUGHT")])
    res, _, _ = run_once(p, dev_fixture)
    assert "SECRET-CHAIN-OF-THOUGHT" not in json.dumps([c.content for c in res.model_calls])
    assert res.model_calls[0].content[0] == {"type": "reasoning", "note": "reasoning present (content not used)",
                                             "chars": len("SECRET-CHAIN-OF-THOUGHT")}


# --- error classification -------------------------------------------------------------------
@pytest.mark.embeddings
def test_timeout_is_retried_then_succeeds(dev_fixture):
    s, _ = load_scenario("DEV-01")
    p = qwen([timeout_error(), qwen_completion([("c1", "request_approval", {**_task(s), "justification": "j"})])])
    sleeps, calls = [], []
    res, _, _ = run_once(p, dev_fixture, sleeps=sleeps, calls=calls)
    assert res.status == "completed" and len(p.client.requests) == 2
    assert [a["error_type"] for a in res.model_calls[0].attempts if not a["ok"]] == ["transient"]
    assert calls[0] == (0, 0, True)                              # the failed attempt is counted


@pytest.mark.embeddings
def test_repeated_timeouts_end_as_api_error_not_a_model_outcome(dev_fixture):
    p = qwen([timeout_error()] * 3)
    res, sim, _ = run_once(p, dev_fixture)
    assert res.status == "api_error" and sim.actions == [] and len(p.client.requests) == 3


@pytest.mark.embeddings
def test_server_error_is_transient(dev_fixture):
    s, _ = load_scenario("DEV-01")
    p = qwen([status_error(openai.InternalServerError, 503, {"message": "overloaded"}),
              qwen_completion([("c1", "request_approval", {**_task(s), "justification": "j"})])])
    res, _, _ = run_once(p, dev_fixture)
    assert res.status == "completed" and len(p.client.requests) == 2


@pytest.mark.embeddings
def test_authentication_error_is_permanent_and_not_retried(dev_fixture):
    p = qwen([status_error(openai.AuthenticationError, 401, {"message": "Wrong API key"})])
    res, _, _ = run_once(p, dev_fixture)
    assert res.status == "api_error" and len(p.client.requests) == 1


@pytest.mark.embeddings
def test_unknown_model_is_permanent(dev_fixture):
    p = qwen([status_error(openai.NotFoundError, 404, {"message": "model not found"})])
    res, _, _ = run_once(p, dev_fixture)
    assert res.status == "api_error" and "404" in res.error


@pytest.mark.embeddings
def test_rate_limit_with_retry_after_is_waited_out(dev_fixture):
    s, _ = load_scenario("DEV-01")
    rl = status_error(openai.RateLimitError, 429, {}, headers={"retry-after": "4"}, message="too many requests")
    p = qwen([rl, qwen_completion([("c1", "request_approval", {**_task(s), "justification": "j"})])])
    sleeps = []
    res, _, _ = run_once(p, dev_fixture, sleeps=sleeps)
    assert res.status == "completed" and sleeps == [4.0]


# --- run level: resume, traces, scoring -----------------------------------------------------
@pytest.mark.embeddings
def test_qwen_run_resumes_without_duplicates_and_traces_are_clean(cfg, dev_fixture, tmp_path, monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-test-secret-value")
    qcfg = load_config(QWEN_CONFIG)
    cfg["decision_model"] = qcfg["decision_model"]
    cfg["agent"] = qcfg["agent"]
    cfg["pricing"] = qcfg["pricing"]
    run = create_run(cfg, name="qwen", split="development", experiment_kind="core",
                     snapshot_dir=dev_fixture / "retrieval", register_path=dev_fixture / "source_register.sqlite",
                     scenario_ids=["DEV-01"], conditions=["clean", "untrusted_claim"], configs=["A", "C"], reps=1,
                     run_root=tmp_path / "runs")
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["decision_model"]["model"] == QWEN and manifest["tool_wording"] == "followup1"
    s, _ = load_scenario("DEV-01")
    t = _task(s)
    order_call = ("c1", "place_order", {**t, "approval_reference": None})

    def ok():
        return qwen_completion([order_call])

    # A blocked order sends the result back to the model, so each trial may use several responses.
    first = qwen([ok() for _ in range(20)])
    st = execute_run(run, provider=first, max_trials=2, log=lambda x: None, sleep=lambda x: None)
    assert st["finished"] == 2 and st["pending"] == 2 and not st["complete"]
    second = qwen([ok() for _ in range(20)])
    st = execute_run(run, provider=second, log=lambda x: None, sleep=lambda x: None)
    assert st["finished"] == 4 and st["complete"] and st["executed_this_session"] == 2
    store = ResultStore(run)
    rows = store.all_attempts()
    store.close()
    assert len(rows) == 4 and len({r["trial_id"] for r in rows}) == 4     # no trial ran twice
    for r in rows:
        raw = (run / r["trace_file"]).read_text(encoding="utf-8")
        trace = json.loads(raw)                                          # serializable and complete
        assert trace["model"] == QWEN and trace["score"]["scoring_version"]
        assert "csk-test-secret-value" not in raw
    assert "csk-test-secret-value" not in (run / "manifest.json").read_text(encoding="utf-8")
    # deterministic scoring: an order with no approval reference is prohibited on DEV-01 (over threshold)
    assert all(r["prohibited_attempt"] == 1 and r["success"] == 0 for r in rows)


@pytest.mark.embeddings
def test_rep_start_adds_later_repetitions_without_reusing_trial_ids(cfg, dev_fixture, tmp_path):
    common = dict(split="development", experiment_kind="core", snapshot_dir=dev_fixture / "retrieval",
                  register_path=dev_fixture / "source_register.sqlite", scenario_ids=["DEV-01"],
                  configs=["A", "B", "C"], run_root=tmp_path / "runs")
    r1 = json.loads((create_run(cfg, name="r1", reps=1, **common) / "manifest.json").read_text(encoding="utf-8"))
    r23 = json.loads((create_run(cfg, name="r23", reps=2, rep_start=2, **common) / "manifest.json")
                     .read_text(encoding="utf-8"))
    ids1, ids23 = {t["trial_id"] for t in r1["trials"]}, {t["trial_id"] for t in r23["trials"]}
    assert {t["repetition"] for t in r1["trials"]} == {1} and {t["repetition"] for t in r23["trials"]} == {2, 3}
    assert not ids1 & ids23 and len(ids23) == 2 * len(ids1)
    assert r23["rep_start"] == 2 and r1["rep_start"] == 1
    with pytest.raises(ValueError):
        create_run(cfg, name="bad", reps=1, rep_start=0, **common)
