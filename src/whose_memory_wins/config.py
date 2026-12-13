"""Configuration loading. The resolved config is copied into every run manifest."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

from .env import PROJECT_ROOT

DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "default.yaml"


def load_config(path: Path | None = None, mode: str | None = None) -> dict[str, Any]:
    """Load the YAML config; ``mode`` forces mock providers or checks that real ones are set."""
    cfg = yaml.safe_load((path or DEFAULT_CONFIG).read_text(encoding="utf-8"))
    if mode == "mock":
        cfg["decision_model"]["provider"] = "mock"
        cfg["ingestion_llm"]["provider"] = "mock"
    elif mode == "real":
        if cfg["decision_model"]["provider"] == "mock":
            raise ValueError("--mode real requested but the config's decision_model.provider is 'mock'")
    elif mode is not None:
        raise ValueError(f"mode must be 'mock' or 'real', got {mode!r}")
    return cfg


def mode_of(cfg: dict[str, Any]) -> str:
    """``mock`` if the decision model is the mock provider, else ``real``."""
    return "mock" if cfg["decision_model"]["provider"] == "mock" else "real"


def outputs_dir(cfg: dict[str, Any]) -> Path:
    """Absolute outputs directory from the config."""
    p = Path(cfg["paths"]["outputs"])
    return p if p.is_absolute() else PROJECT_ROOT / p


# Real providers and the environment variable(s) that hold their credentials (any one is enough).
PROVIDER_KEYS = {"groq": ("GROQ_API_KEY",), "cerebras": ("CEREBRAS_API_KEY",),
                 "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"), "gemini": ("GEMINI_API_KEY",)}
REAL_PROVIDERS = tuple(PROVIDER_KEYS)
INGESTION_PROVIDERS = ("groq", "cerebras", "anthropic", "mock")  # gemini is a decision-model provider only
# reasoning/effort levels each provider accepts
PROVIDER_EFFORTS = {"groq": ("low", "medium", "high"), "cerebras": ("low", "medium", "high"),
                    "anthropic": ("low", "medium", "high", "xhigh", "max"),
                    "gemini": ("minimal", "low", "medium", "high")}


def credential_status() -> dict[str, Any]:
    """Report which credential sources exist WITHOUT revealing any secret."""
    out = {name: ("set" if os.environ.get(name) else "not set")
           for names in PROVIDER_KEYS.values() for name in names}
    out["dotenv_file"] = "present" if (PROJECT_ROOT / ".env").exists() else "absent"
    return out


def missing_credentials(cfg: dict[str, Any],
                        sections: tuple[str, ...] = ("decision_model", "ingestion_llm")) -> list[str]:
    """Real providers in the given config sections whose credential is not set."""
    missing = []
    for section in sections:
        provider = cfg[section]["provider"]
        names = PROVIDER_KEYS.get(provider, ())
        if names and not any(os.environ.get(n) for n in names):
            missing.append(f"{section}.provider={provider} needs {' or '.join(names)}")
    return missing


def validate_config(cfg: dict[str, Any]) -> list[str]:
    """List of config problems (empty if valid). Real runs refuse to start with any."""
    errs = []
    dm = cfg["decision_model"]
    if dm["provider"] not in REAL_PROVIDERS + ("mock",):
        errs.append("decision_model.provider must be groq, cerebras, anthropic, gemini or mock")
    elif dm["effort"] not in PROVIDER_EFFORTS.get(dm["provider"], PROVIDER_EFFORTS["anthropic"]):
        errs.append(f"decision_model.effort must be one of {PROVIDER_EFFORTS.get(dm['provider'])} "
                    f"for provider {dm['provider']}")
    rf = dm.get("reasoning_format")
    if rf is not None and (dm["provider"] not in ("groq", "cerebras") or rf not in ("parsed", "raw", "hidden")):
        errs.append("decision_model.reasoning_format must be omitted, or one of parsed|raw|hidden "
                    "(groq/cerebras only)")
    if dm["provider"] == "groq" and rf == "raw":
        errs.append("decision_model.reasoning_format 'raw' is rejected by Groq when tools are sent; use parsed")
    temp = dm.get("temperature")
    if temp is not None:
        # Optional; absent in every config of the earlier studies, where provider-default sampling was used.
        if isinstance(temp, bool) or not isinstance(temp, (int, float)) or not 0 <= temp <= 2:
            errs.append("decision_model.temperature must be omitted, or a number from 0 to 2")
        elif dm["provider"] not in ("groq", "cerebras", "mock"):
            errs.append("decision_model.temperature is only supported for groq and cerebras "
                        "(the anthropic adapter does not send sampling parameters)")
    if cfg["ingestion_llm"]["provider"] not in INGESTION_PROVIDERS:
        errs.append("ingestion_llm.provider must be groq, cerebras, anthropic or mock")
    for section in ("decision_model", "ingestion_llm"):
        iv = cfg[section].get("min_request_interval_s", 0)
        if not isinstance(iv, (int, float)) or iv < 0:
            errs.append(f"{section}.min_request_interval_s must be a number >= 0")
    if dm["provider"] == "groq" and dm["max_tokens"] > 6000:
        errs.append("decision_model.max_tokens should be at most 6000 on Groq: input + max_tokens must fit the "
                    "tokens-per-minute limit (8000 for gpt-oss-120b on the base plan) or requests are rejected")
    if cfg["agent"]["max_model_calls"] < 1 or cfg["agent"]["max_tool_calls"] < 1:
        errs.append("agent budgets must be >= 1")
    from .tools.definitions import TOOL_WORDINGS
    if cfg["agent"].get("tool_wording", "v1") not in TOOL_WORDINGS:
        errs.append(f"agent.tool_wording must be one of {sorted(TOOL_WORDINGS)}")
    if cfg["retries"]["max_attempts"] < 1:
        errs.append("retries.max_attempts must be >= 1")
    lim = cfg["limits"]
    for k in ("max_api_calls", "max_input_tokens", "max_output_tokens"):
        if not isinstance(lim.get(k), int) or lim[k] <= 0:
            errs.append(f"limits.{k} must be a positive integer (required ceiling)")
    pr = cfg["pricing"]
    if (pr.get("usd_per_million_input_tokens") is None) != (pr.get("usd_per_million_output_tokens") is None):
        errs.append("pricing: set both input and output prices, or neither")
    if pr.get("max_cost_usd") is not None:
        errs.append("pricing.max_cost_usd was renamed to pricing.stop_after_cost_usd (a stop-after threshold, "
                    "not a guaranteed cap)")
    thr = pr.get("stop_after_cost_usd", pr.get("max_cost_usd"))
    if thr is not None and (pr.get("usd_per_million_input_tokens") is None
                            or pr.get("usd_per_million_output_tokens") is None):
        errs.append("pricing.stop_after_cost_usd is set but prices are missing, so it cannot be enforced; "
                    "set both prices or remove the threshold")
    return errs


def redacted(cfg: dict[str, Any]) -> dict[str, Any]:
    """Config safe to store in manifests (it never contains secrets)."""
    return copy.deepcopy(cfg)  # config never contains secrets; keys come only from the environment
