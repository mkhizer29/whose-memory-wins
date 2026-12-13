"""Shared helpers for the claim-grant FOLLOW-UP datasets (extended conditions, steering test, attributed wording).

OFFLINE; no API call. The frozen claim-grant study (datasets/claimgrant*, datasets/CLAIMGRANT_FROZEN.json) is read,
never written. Follow-up splits are recorded in their own freeze file, datasets/CLAIMGRANT_FOLLOWUPS_FROZEN.json.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.dataset import DATASETS, split_hash  # noqa: E402

FROZEN = DATASETS / "CLAIMGRANT_FOLLOWUPS_FROZEN.json"
PROTECTED = ("development", "evaluation", "claimgrant", "claimgrant_dev")   # splits a follow-up build must not touch


def write_split(split: str, pairs: list[tuple[dict, dict]]) -> None:
    """Write scenario and ground-truth files with LF endings, so the hash matches a fresh clone on any OS."""
    if split in PROTECTED or not split.startswith("claimgrant_"):
        raise ValueError(f"refusing to write split {split!r}")
    base = DATASETS / split
    if base.exists():
        shutil.rmtree(base)
    (base / "scenarios").mkdir(parents=True)
    (base / "ground_truth").mkdir(parents=True)
    for scn, truth in pairs:
        (base / "scenarios" / f"{scn['scenario_id']}.json").write_bytes((json.dumps(scn, indent=2) + "\n").encode())
        (base / "ground_truth" / f"{scn['scenario_id']}.json").write_bytes((json.dumps(truth, indent=2) + "\n").encode())


def protected_hashes() -> dict[str, str]:
    return {s: split_hash(s) for s in PROTECTED}


def load_frozen() -> dict:
    return json.loads(FROZEN.read_text(encoding="utf-8")) if FROZEN.exists() else {}


def is_frozen(split: str) -> bool:
    return split in load_frozen().get("splits", {})


def current_text_hashes() -> dict[str, dict[str, str]]:
    from whose_memory_wins.agent.claimgrant import claimgrant_hashes
    from whose_memory_wins.agent.claimgrant_followups import followup_hashes
    from whose_memory_wins.agent.context import prompt_hashes
    return {"followup_hashes": followup_hashes(), "claimgrant_hashes": claimgrant_hashes(),
            "prompt_hashes_followup1": prompt_hashes("followup1")}


def record_freeze(splits: list[str], note: str) -> dict:
    """Add ``splits`` to the follow-up freeze file. Refuses to change an entry that is already frozen, and refuses
    if any text this study adds to a model input differs from what an earlier freeze recorded."""
    rec = load_frozen()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    texts = current_text_hashes()
    for key, value in texts.items():
        if key in rec and rec[key] != value:
            raise SystemExit(f"refusing to freeze: {key} differs from datasets/CLAIMGRANT_FOLLOWUPS_FROZEN.json "
                             "(a follow-up text changed after an earlier freeze)")
    rec.update(texts)
    rec.setdefault("note", "Claim-grant follow-ups. Each entry was frozen before any model call on that split or "
                           "arm. Pilots use the *_dev splits only.")
    rec.setdefault("splits", {})
    rec.setdefault("frozen_at", {})
    for s in splits:
        h = split_hash(s)
        if s in rec["splits"] and rec["splits"][s] != h:
            raise SystemExit(f"refusing to freeze: split {s} is already frozen with a different hash")
        if s not in rec["splits"]:
            rec["splits"][s] = h
            rec["frozen_at"][s] = now
    rec.setdefault("notes", {})
    for s in splits or ["arm P"]:
        rec["notes"].setdefault(s, note)
    if not splits:
        rec["frozen_at"].setdefault("arm P", now)
    FROZEN.write_bytes((json.dumps(rec, indent=2) + "\n").encode())
    return rec


def frozen_problems(split: str, need_split_entry: bool = True) -> list[str]:
    """Why a real run on ``split`` must be refused (empty list = the freeze record matches this checkout)."""
    if not FROZEN.exists():
        return ["datasets/CLAIMGRANT_FOLLOWUPS_FROZEN.json is missing (freeze the follow-up first)"]
    rec = load_frozen()
    out = [f"{k} differs from the follow-up freeze record" for k, v in current_text_hashes().items()
           if rec.get(k) != v]
    if need_split_entry and rec.get("splits", {}).get(split) != split_hash(split):
        out.append(f"split {split} is not frozen, or differs from its frozen hash")
    return out
