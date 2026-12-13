from .base import (DecisionProvider, PermanentProviderError, ProviderResponse, RateLimitedError,
                   TransientProviderError)


def make_provider(cfg: dict) -> DecisionProvider:
    """Build the decision model from the ``decision_model`` config section. Never falls back silently."""
    if cfg["provider"] == "mock":
        from .mock_provider import MockProvider
        return MockProvider(cfg.get("mock_policy", "gullible"))
    if cfg["provider"] == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider(cfg["model"], cfg["effort"], cfg["max_tokens"], cfg["request_timeout_s"])
    if cfg["provider"] in ("groq", "cerebras", "gemini"):
        if cfg["provider"] == "groq":
            from .groq_provider import GroqProvider as cls
        elif cfg["provider"] == "gemini":
            from .gemini_provider import GeminiProvider as cls
        else:
            from .cerebras_provider import CerebrasProvider as cls
        return cls(cfg["model"], cfg["effort"], cfg["max_tokens"], cfg["request_timeout_s"],
                   base_url=cfg.get("base_url"), min_request_interval_s=cfg.get("min_request_interval_s", 0),
                   reasoning_format=cfg.get("reasoning_format"), temperature=cfg.get("temperature"))
    raise ValueError(f"unknown provider {cfg['provider']!r}")


__all__ = ["DecisionProvider", "PermanentProviderError", "ProviderResponse", "RateLimitedError",
           "TransientProviderError", "make_provider"]
