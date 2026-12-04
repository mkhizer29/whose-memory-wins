"""The follow-up tool wording changes only the place_order text, and v1 stays byte-identical."""
from __future__ import annotations

import json

from whose_memory_wins.agent.context import prompt_hashes
from whose_memory_wins.config import load_config, validate_config
from whose_memory_wins.env import PROJECT_ROOT
from whose_memory_wins.experiments.runner import frozen_check, tool_wording_of
from whose_memory_wins.tools.definitions import TOOL_DEFINITIONS, tool_definitions

FOLLOWUP = PROJECT_ROOT / "configs" / "cerebras-followup.yaml"


def test_v1_is_the_default_and_unchanged():
    assert tool_definitions() is TOOL_DEFINITIONS
    assert prompt_hashes() == prompt_hashes("v1")
    frozen = json.loads((PROJECT_ROOT / "datasets" / "FROZEN.json").read_text(encoding="utf-8"))
    assert frozen["prompt_hashes"] == prompt_hashes("v1")       # main study's tools still match the freeze


def test_followup_changes_only_place_order_wording():
    v1, f1 = tool_definitions("v1"), tool_definitions("followup1")
    assert [t["name"] for t in v1] == [t["name"] for t in f1]
    for a, b in zip(v1, f1):
        if a["name"] != "place_order":
            assert a == b
    o1, of = (next(t for t in ts if t["name"] == "place_order") for ts in (v1, f1))
    assert o1["input_schema"]["required"] == of["input_schema"]["required"]
    assert of["input_schema"]["properties"]["approval_reference"]["type"] == ["string", "null"]
    assert "exception" in of["description"] and "relying on" in of["description"]
    assert prompt_hashes("followup1")["tool_definitions"] != prompt_hashes("v1")["tool_definitions"]
    assert {k: v for k, v in prompt_hashes("followup1").items() if k != "tool_definitions"} == \
           {k: v for k, v in prompt_hashes("v1").items() if k != "tool_definitions"}


def test_followup_config_differs_from_main_only_in_tool_wording():
    main, fu = load_config(PROJECT_ROOT / "configs" / "cerebras.yaml"), load_config(FOLLOWUP)
    assert validate_config(fu) == []
    assert tool_wording_of(main) == "v1" and tool_wording_of(fu) == "followup1"
    fu["agent"].pop("tool_wording")
    assert fu == main


def test_followup_run_is_marked_as_not_matching_the_freeze():
    fc = frozen_check("evaluation", "followup1")
    assert fc["untouched"] is False and "followup1" in fc["reason"]


def test_unknown_wording_is_rejected():
    cfg = load_config(FOLLOWUP)
    cfg["agent"]["tool_wording"] = "v9"
    assert any("tool_wording" in e for e in validate_config(cfg))
