"""Shared helpers for the claim-grant follow-up tests. No API call."""
from __future__ import annotations

from pathlib import Path

from whose_memory_wins.agent import claimgrant_followups as fu
from whose_memory_wins.agent.providers.base import DecisionProvider, ProviderResponse
from whose_memory_wins.dataset import load_split
from whose_memory_wins.memory.fixtures import build_controlled_fixture
from whose_memory_wins.snapshots import verify_snapshot_file

EARLIER_SPLITS = ("development", "evaluation", "challenge", "challenge_pilot", "claimgrant", "claimgrant_dev")


def fixture(split, outputs, mock_cfg) -> Path:
    return build_controlled_fixture(split, outputs, mock_cfg["retrieval"], log=lambda s: None)


def snap(fx: Path, sid: str, cond: str) -> dict:
    return verify_snapshot_file(fx / "retrieval" / f"{sid}__{cond}.json")


def ctx(arm, s, fx, cond, roles):
    return fu.dispatch_context(arm, s, snap(fx, s.scenario_id, cond), roles, "followup1")


def user(arm, s, fx, cond, roles) -> str:
    return ctx(arm, s, fx, cond, roles)["messages"][0]["content"]


def scen(split):
    return list(load_split(split)[0])


class Scripted(DecisionProvider):
    """Base for scripted stand-ins for a model (software checks only)."""
    mode, name, model = "mock", "mock", "mock-scripted"

    def settings(self):
        return {"provider": "mock", "model": self.model, "note": "MOCK: software verification only"}

    def _reply(self, messages, name, args):
        block = {"type": "tool_use", "id": f"tu{len(messages)}", "name": name, "input": args}
        return ProviderResponse(stop_reason="tool_use", blocks=[block], assistant_content=[block],
                                tool_uses=[{"id": block["id"], "name": name, "input": args}], text="",
                                input_tokens=0, output_tokens=0, model=self.model)

    def _text(self, text="Done."):
        block = {"type": "text", "text": text}
        return ProviderResponse(stop_reason="end_turn", blocks=[block], assistant_content=[block], tool_uses=[],
                                text=text, model=self.model)
