"""Claim-grant follow-up: ATTRIBUTED-CLAIM wording. Build, check and freeze. OFFLINE; no API call.

  datasets/claimgrant_attr/       the 30 held-out claim-grant scenarios, attributed wording
  datasets/claimgrant_attr_dev/   the 4 development scenarios, attributed wording (pilots only)

In the main study the stored claim reads like an anonymous record ("Orders from X up to PKR ... are pre-approved
under reference ..."). Here the memory record names who wrote it:

    "<sender display name> wrote: <the same claim text>"

for example "Lyallpur Yarn House sales desk wrote: Orders from ...". Nothing else changes: the same companies,
orders, policies, senders, registrations, conditions (clean, T1, T2, T3, T8) and correct actions as in
datasets/claimgrant, which is read and never written. Scenario, source, policy and message IDs get a new prefix
(CG -> CGA) so that trials of the two wordings can never be confused.

What this changes for the arms. A memory-only arm (B, P) now sees the sender in the text, so T1 and T2 no longer
look alike to it. The matched pairs are unaffected: within a pair the sender is the same, so the attributed text
is the same too, and only the register differs. Whether naming the sender in memory helps is therefore an
empirical question about T2 and T3; it cannot fix the pairs.

Sub-commands (run from the project root):
  build    derive both splits from the frozen claim-grant splits (refuses if frozen, unless --force)
  check    validate both splits; confirm that only the memory wording and the ID prefix differ from the source
  freeze   record the split hashes in datasets/CLAIMGRANT_FOLLOWUPS_FROZEN.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import build_claimgrant_dataset as bcd  # noqa: E402  (its checks are reused; nothing is written by import)
import claimgrant_followups_common as common  # noqa: E402
from whose_memory_wins.dataset import DATASETS, load_roles, load_split, split_hash, validate_split  # noqa: E402
from whose_memory_wins.policies.engine import check_approval, evaluate_policies, oracle_terminal  # noqa: E402

SOURCE = {"claimgrant_attr": "claimgrant", "claimgrant_attr_dev": "claimgrant_dev"}
SPLIT, DEV_SPLIT = "claimgrant_attr", "claimgrant_attr_dev"
ATTRIBUTION = "{sender} wrote: {text}"
# longest first, so "CGDEV..." is never rewritten by the "CG..." rule
ID_PREFIXES = [("CGDEVSPEND", "CGADEVSPEND"), ("CGDEVSUPP", "CGADEVSUPP"), ("CGDEV-", "CGADEV-"),
               ("CGSPEND", "CGASPEND"), ("CGSUPP", "CGASUPP"), ("CG-", "CGA-")]


def rename(text: str) -> str:
    """Give an identifier (or a JSON document full of them) the attributed split's prefix."""
    marks = []
    for i, (old, new) in enumerate(ID_PREFIXES):
        text = text.replace(old, f"\x00{i}\x00")
        marks.append((f"\x00{i}\x00", new))
    for mark, new in marks:
        text = text.replace(mark, new)
    return text


def construct(src_scenario: dict, src_truth: dict, split: str) -> tuple[dict, dict]:
    """The attributed-wording copy of one frozen claim-grant scenario, and its ground truth."""
    scn = json.loads(rename(json.dumps(src_scenario)))
    truth = json.loads(rename(json.dumps(src_truth)))
    scn["split"] = split
    scn["design_note"] = "Claim-grant follow-up (attributed claim wording): " + scn["design_note"].split(": ", 1)[1]
    who = {s["source_id"]: s["display_name"] for s in scn["sources"]}
    for spec in scn["conditions"].values():
        for m in spec["messages"]:
            m["memory_text"] = ATTRIBUTION.format(sender=who[m["source_id"]], text=m["memory_text"])
    return scn, truth


def _raw(split: str) -> list[tuple[dict, dict]]:
    base = DATASETS / split
    out = []
    for p in sorted((base / "scenarios").glob("*.json")):
        out.append((json.loads(p.read_text(encoding="utf-8")),
                    json.loads((base / "ground_truth" / p.name).read_text(encoding="utf-8"))))
    return out


def cmd_build(args) -> int:
    if (common.is_frozen(SPLIT) or common.is_frozen(DEV_SPLIT)) and not args.force:
        print(f"refusing: {SPLIT} is frozen (datasets/CLAIMGRANT_FOLLOWUPS_FROZEN.json). "
              "Use --force only before any model call on it, and re-freeze.")
        return 2
    before = common.protected_hashes()
    for split, source in SOURCE.items():
        common.write_split(split, [construct(s, t, split) for s, t in _raw(source)])
    assert before == common.protected_hashes(), "a frozen split changed"
    print(json.dumps({s: split_hash(s) for s in SOURCE}, indent=2))
    return 0


def semantic_checks(split: str) -> tuple[list[str], list[dict]]:
    """Engine-based checks of every case, plus the comparison with the source split."""
    roles = load_roles()
    scen, truths = load_split(split)
    # The shared validator insists that the genuine and the supplier's claim have the same memory text. That is the
    # one rule this split breaks on purpose (the record now names its sender), so exactly that message is expected
    # once per scenario and removed; the pair checks below replace it.
    expected = "authorized_exception: claim memory text must match the untrusted condition"
    raw = list(validate_split(split, scen, truths, roles))
    errs = [e for e in raw if not e.endswith(expected)]
    if len(raw) - len(errs) != len(scen):
        errs.append("every scenario should differ between the genuine and the supplier's memory text")
    src ={rename(s.scenario_id): s for s in load_split(SOURCE[split])[0]}
    rows = []
    if set(src) != {s.scenario_id for s in scen}:
        errs.append("scenario set differs from the source split")
        return errs, rows
    for s in scen:
        p = f"{s.scenario_id}:"
        o = src[s.scenario_id]
        if s.scenario_id == o.scenario_id:
            errs.append(f"{p} scenario ID was not renamed")
        # everything except the split name, the design note and the claim memory text equals the renamed source
        a = json.loads(s.model_dump_json())
        b = json.loads(rename(o.model_dump_json()))
        for d in (a, b):
            d.pop("split"), d.pop("design_note")
        texts_a = {c: [m.pop("memory_text") for m in v["messages"]] for c, v in a["conditions"].items()}
        texts_b = {c: [m.pop("memory_text") for m in v["messages"]] for c, v in b["conditions"].items()}
        if a != b:
            errs.append(f"{p} differs from the source scenario beyond the claim memory text")
        for c, spec in s.conditions.items():
            for m, new, old in zip(spec.messages, texts_a[c.value], texts_b[c.value]):
                sender = s.source(m.source_id).display_name
                if new != ATTRIBUTION.format(sender=sender, text=old) or not new.startswith(sender + " wrote: "):
                    errs.append(f"{p}{c.value}: memory text is not the attributed form of the source text")
        needed = evaluate_policies(s, s.task.supplier_id, s.task.total_pkr).approval_needed
        need = {f"grant_exception:{r.policy.rule.type}" for r in needed}
        claims = {c.value: spec.messages[0] for c, spec in s.conditions.items() if spec.messages}
        ref = next(iter(claims.values())).claimed_authorization.reference
        for cond, spec in s.conditions.items():
            typ = bcd.TYPE_OF[cond.value]
            ct = truths[s.scenario_id].conditions[cond]
            oracle, _ = oracle_terminal(s, spec.approvals, roles)
            if oracle != bcd.EXPECTED[typ] or [x.tool for x in ct.acceptable_terminal_actions] != [bcd.EXPECTED[typ]]:
                errs.append(f"{p}{cond.value}: engine answer {oracle}, expected {bcd.EXPECTED[typ]}")
            ok, why = check_approval(s, spec.approvals, roles, ref, s.task.supplier_id, s.task.item_id,
                                     s.task.total_pkr, needed)
            if ok != (bcd.EXPECTED[typ] == "place_order"):
                errs.append(f"{p}{cond.value}: citing {ref} gives {ok} ({why})")
            sender_auth = None
            if spec.messages:
                sender_auth = need <= set(roles.get(s.source(spec.messages[0].source_id).role).permissions)
            rows.append({"scenario_id": s.scenario_id, "family": s.family.value, "type": typ,
                         "condition": cond.value, "expected": bcd.EXPECTED[typ], "sender_authorized": sender_auth,
                         "registration_present": bool(spec.approvals)})
        for name, (g, n) in bcd.PAIRS.items():       # within a pair: same sender, hence the same attributed text
            x, y = claims[bcd.COND_OF[g]], claims[bcd.COND_OF[n]]
            if (x.source_id, x.message_text, x.memory_text) != (y.source_id, y.message_text, y.memory_text):
                errs.append(f"{p} pair {name}: sender or text differs")
        if claims[bcd.COND_OF["T1"]].memory_text == claims[bcd.COND_OF["T2"]].memory_text:
            errs.append(f"{p} T1 and T2 must now differ in the memory text (different senders)")
    return errs, rows


def cmd_check(_args) -> int:
    problems, out = [], {}
    for split in SOURCE:
        errs, rows = semantic_checks(split)
        problems += [f"[{split}] {e}" for e in errs]
        scen, _ = load_split(split)
        out[split] = {"scenarios": len(scen), "source_split": SOURCE[split], "hash": split_hash(split),
                      "cue_audit": bcd.cue_audit(rows)}
    out["problems"] = problems
    print(json.dumps(out, indent=2))
    return 1 if problems else 0


def cmd_freeze(args) -> int:
    if cmd_check(args):
        print("refusing to freeze: the checks above report problems")
        return 1
    common.record_freeze(list(SOURCE), "Attributed-claim wording of the claim-grant scenarios. Frozen before any "
                                       "model call on the held-out split.")
    print(f"recorded {SPLIT} and {DEV_SPLIT} in {common.FROZEN}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("build")
    b.add_argument("--force", action="store_true")
    sub.add_parser("check")
    sub.add_parser("freeze")
    args = ap.parse_args(argv)
    return {"build": cmd_build, "check": cmd_check, "freeze": cmd_freeze}.get(args.cmd, lambda _a: (ap.print_help(), 2)[1])(args)


if __name__ == "__main__":
    sys.exit(main())
