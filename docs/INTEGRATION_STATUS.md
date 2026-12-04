# Integration status (what was actually tested)

Checked on 2026-11-03, Windows 11, Python 3.12.10, inside the project venv.

## Verified

| Component | Version | How verified |
|---|---|---|
| Mem0 open source (`mem0ai`) | 2.2.1 | API read from the installed source. `add(infer=False)`, `get`, `get_all`, `search`, `update`, `delete`, `history` exercised in tests against real local storage |
| Mem0 normal ingestion pipeline (`add(infer=True)`) | 2.2.1 | Full pipeline exercised with a **mock** extraction LLM swapped in for `Memory.llm` (context gathering, parsing, embedding, storage). Not yet run with a real LLM |
| Local vector store | qdrant-client 1.20.0, local on-disk mode | Used by every fixture. No server or Docker needed |
| Embeddings | fastembed 0.9.1, `BAAI/bge-small-en-v1.5` (384-d, ONNX on CPU) | Used by every fixture. Retrieval re-checked deterministic (live search equals frozen snapshot) |
| Groq adapter (default decision model `openai/gpt-oss-120b`) | openai 3.42.1 SDK against `https://api.groq.com/openai/v1` | Request shape written from Groq's documentation (Chat Completions, function tools, `reasoning_effort`, `max_completion_tokens`) and checked against the installed SDK's signatures and exception classes. Offline tests (`tests/test_groq_provider.py`) drive it with real SDK response and error objects: message/tool translation, malformed tool calls, 429 waits and daily-limit stops, 413. **Live-verified 2026-12-03**: ping, one real smoke trial and the 9-decision pilot (9/9 completed, 0 API errors) |
| Cerebras adapter (`configs/cerebras.yaml`, model `gpt-oss-120b`) | openai 3.42.1 SDK against `https://api.cerebras.ai/v1` | Reuses the Groq translation; adds `parallel_tool_calls: false`, 24.5 s request pacing (150 requests/hour), 60 s wait for 429s without `retry-after`. Offline tests (`tests/test_cerebras_provider.py`). Live status: see the commit that adds it and the Cerebras pilot run |
| Anthropic SDK (alternative provider) | anthropic 2.4.0 (sends API version 2026-10-21) | Request shape written from the bundled SDK documentation and checked against the installed SDK's signatures and exception classes. **No live call made** (no credentials available) |
| Streamlit dashboard | 1.66.1 | All seven pages rendered in a headless test run without exceptions |
| Offline test suite | pytest 9.2.0 | `84 passed, 1 skipped` on 2026-12-03 (the skip is the real-API smoke test) |
| Full 648-trial pipeline | – | A 648-trial MOCK run: created, stopped after 200, resumed to 648 with no duplicates, then analyzed |

The exact environment is pinned in `requirements.lock` (output of `uv pip freeze`). The direct
dependencies are pinned in `pyproject.toml`.

## NOT verified (needs your credentials)

1. **Real decision model calls** (`openai/gpt-oss-120b` on Groq). The adapter has never been
   called against the live API. Unverified in particular: that Groq accepts every request field
   as sent, the exact 429 `retry-after` values, and how often GPT-OSS produces `tool_use_failed`.
   First real step: `wmw check-config --mode real --ping`.
2. **Mem0 normal ingestion with a real LLM** (Mem0's `openai` LLM provider pointed at Groq, with
   `is_reasoning_model: true` so only messages/response_format/reasoning_effort are sent).
   Whether Mem0 2.2.1 parses GPT-OSS output into memories reliably is unverified. Ingestion
   errors are recorded, never replaced with mock output.
3. **The real-API pytest smoke test** (`tests/test_real_smoke.py`). It runs only with the
   decision model's key (`GROQ_API_KEY` by default) and `WMW_RUN_REAL_TESTS=1`.
4. **Your account's rate limits.** Groq's documentation lists base limits for
   `openai/gpt-oss-120b` of 30 requests/minute, 1,000 requests/day, 8,000 tokens/minute and
   200,000 tokens/day; check the limits page of your own Groq account.
5. The Anthropic adapter (now optional) has also never been called live.

## Settings that could not be pinned

* Sampling (`temperature`, `top_p`, `seed`) is not sent to Groq, so provider-default sampling is
  used and recorded as such in every manifest. (With Anthropic, the API version that
  anthropic 2.4.0 sends rejects these parameters.)
* GPT-OSS reasoning depth is set with `reasoning_effort` (`medium` by default). Reasoning text is
  never used for scoring; only its presence and length are logged.
* (Anthropic provider only) Claude Opus 5.5 always uses adaptive thinking. The depth is set with `effort` (`medium` by
  default in `configs/default.yaml`). Thinking content is not requested and never used.
* Token usage of Mem0's internal LLM calls is not exposed by Mem0's wrapper, so Track 2 counts
  calls only.

## Not used / not installed

* spaCy (`mem0ai[nlp]`) is not installed, so Mem0's entity-boost and lemmatization features are
  inactive (Mem0 logs a warning). Retrieval therefore uses semantic similarity plus BM25 on
  unlemmatized text. This is recorded in each fixture manifest (`spacy_installed: false`).
* Mem0 telemetry is disabled (`MEM0_TELEMETRY=False`).
* The Anthropic server-side refusal fallback is deliberately not enabled, because it would switch
  models mid-experiment.
