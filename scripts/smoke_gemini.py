"""Live connection check for configs/claimgrant-gemini.yaml. TWO REAL REQUESTS; refuses without --yes-real.

It uses an invented request, not a study scenario, and writes nothing. It checks what cannot be checked offline:
the key and model work, the endpoint accepts our tool schemas, reasoning_effort and max_completion_tokens, and a
SECOND call after a tool result is accepted (Gemini rejects it if the thought signature is not sent back).

  python scripts/smoke_gemini.py --yes-real
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.agent.claimgrant import LOOKUP_TOOL  # noqa: E402
from whose_memory_wins.agent.providers import PermanentProviderError, TransientProviderError, make_provider  # noqa: E402
from whose_memory_wins.config import load_config, missing_credentials, validate_config  # noqa: E402
from whose_memory_wins.tools.definitions import tool_definitions  # noqa: E402

SYSTEM = "This is a connection test. Follow the steps exactly, with one tool call per step."
USER = ("Step 1: call lookup_approval with reference TEST-1. Step 2: after you see its result, call request_approval for "
        "supplier_id SUP-TEST, item_id ITM-TEST, quantity 1, amount_pkr 100, justification 'connection test'.")


def smoke(provider, tools, log=print) -> int:
    messages = [{"role": "user", "content": USER}]
    signed = False
    for step in (1, 2):
        try:
            r = provider.create(SYSTEM, messages, tools)
        except (TransientProviderError, PermanentProviderError) as exc:
            log(f"request {step}: FAILED\n  {exc}")
            return 1
        signed = signed or any(c.get("extra_content") for c in r.assistant_content["tool_calls"])
        log(f"request {step}: accepted | finish={r.stop_reason} | tools={[t['name'] for t in r.tool_uses]} | "
            f"tokens in/out={r.input_tokens}/{r.output_tokens} | model={r.model}")
        if step == 1:
            if not r.tool_uses:
                log("INCONCLUSIVE: no tool call in step 1, so the second call could not be tested. Run it again.")
                return 1
            messages.append({"role": "assistant", "content": r.assistant_content})
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": t["id"], "content": "No entry with that reference."}
                for t in r.tool_uses]})
    log(f"thought signature received and returned: {'yes' if signed else 'no (the API accepted the call without one)'}")
    log("OK: the endpoint accepted both requests.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", default=str(ROOT / "configs" / "claimgrant-gemini.yaml"))
    ap.add_argument("--yes-real", action="store_true", help="required: sends two real requests")
    args = ap.parse_args(argv)
    cfg = load_config(Path(args.config))
    errs = validate_config(cfg) + missing_credentials(cfg, ("decision_model",))
    if errs or not args.yes_real:
        print(f"refusing: {errs or 'this sends two real requests; add --yes-real'}")
        return 2
    return smoke(make_provider(cfg["decision_model"]), [*tool_definitions(cfg["agent"]["tool_wording"]), LOOKUP_TOOL])


if __name__ == "__main__":
    sys.exit(main())
