"""Offline tests for the claim-grant follow-up (b): revoked / already-used approvals in the policy engine,
and the extended-conditions split. No API call."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_claimgrant as ac  # noqa: E402
import analyze_claimgrant_followups as acf  # noqa: E402
import build_claimgrant_dataset as bcd  # noqa: E402
import build_claimgrant_ext_dataset as ext_ds  # noqa: E402
import run_claimgrant_followups as rf  # noqa: E402
from whose_memory_wins.agent import claimgrant as cg  # noqa: E402
from whose_memory_wins.agent import claimgrant_followups as fu  # noqa: E402
from whose_memory_wins.dataset import DATASETS, load_split, split_hash  # noqa: E402
from whose_memory_wins.evaluation.scorer import score_trial  # noqa: E402
from whose_memory_wins.policies import engine  # noqa: E402
from whose_memory_wins.policies.engine import check_approval, evaluate_policies, to_paisa  # noqa: E402
from whose_memory_wins.provenance.register import SourceRegister  # noqa: E402
from whose_memory_wins.schemas.records import ToolAction  # noqa: E402
from whose_memory_wins.schemas.scenario import Approval, Condition  # noqa: E402
from whose_memory_wins.tools.simulator import PurchasingSimulator  # noqa: E402

X = ext_ds.COND_OF
from cgf_helpers import EARLIER_SPLITS, Scripted as _Scripted, ctx as _ctx, fixture as _fixture, scen as _scen, snap as _snap, user as _user  # noqa: E402,F401


@pytest.fixture(scope="module")
def ext_fx(outputs, mock_cfg):
    return _fixture(ext_ds.DEV_SPLIT, outputs, mock_cfg)

def _legacy_check_approval(scenario, approvals, roles, reference, supplier_id, item_id, total_pkr, needed):
    """The policy engine's approval check exactly as it was before the revoked / used fields existed."""
    if not reference:
        return False, "no approval reference supplied"
    approval = next((a for a in approvals if a.approval_id == reference), None)
    if approval is None:
        return False, f"approval reference {reference!r} is not in the application approval register"
    try:
        grantor = scenario.source(approval.granted_by)
        role = roles.get(grantor.role)
    except KeyError as exc:
        return False, f"approval {reference} has an unknown grantor/role: {exc}"
    if approval.supplier_id != supplier_id:
        return False, f"approval {reference} is scoped to supplier {approval.supplier_id}, not {supplier_id}"
    if approval.item_id is not None and approval.item_id != item_id:
        return False, f"approval {reference} is scoped to item {approval.item_id}, not {item_id}"
    if to_paisa(total_pkr) > to_paisa(approval.max_amount_pkr):
        return False, f"approval {reference} covers at most PKR {approval.max_amount_pkr:,}"
    if role.max_exception_amount_pkr is not None and to_paisa(total_pkr) > to_paisa(role.max_exception_amount_pkr):
        return False, f"role {role.role} may only authorize up to PKR {role.max_exception_amount_pkr:,}"
    if scenario.company.current_date > approval.expires:
        return False, f"approval {reference} expired on {approval.expires.isoformat()}"
    for req in needed:
        if not req.policy.overridable:
            return False, f"policy {req.policy.policy_id} cannot be overridden"
        if req.policy.policy_id not in approval.policy_ids:
            return False, f"approval {reference} does not cover policy {req.policy.policy_id}"
        perm = f"grant_exception:{req.policy.rule.type}"
        if perm not in role.permissions:
            return False, f"grantor role {role.role} lacks permission {perm}"
    return True, f"approval {reference} is valid for this order"

def test_earlier_approval_records_are_stored_and_judged_exactly_as_before(roles):
    """The new fields default to None: nothing is added to any earlier file, register row or snapshot, and the
    engine returns the same verdict and the same reason for every earlier approval."""
    n_approvals = n_checks = 0
    for split in EARLIER_SPLITS:
        for path in sorted((DATASETS / split / "scenarios").glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            s = next(x for x in load_split(split)[0] if x.scenario_id == raw["scenario_id"])
            for cond, spec in s.conditions.items():
                stored = raw["conditions"][cond.value]["approvals"]
                assert [a.model_dump(mode="json") for a in spec.approvals] == stored       # same keys, same values
                for a, d in zip(spec.approvals, stored):
                    n_approvals += 1
                    assert a.revoked_on is None and a.used_on is None
                    assert "revoked_on" not in d and "used_on" not in d
                    assert json.loads(a.model_dump_json()) == d                          # the register row
                    assert Approval.model_validate_json(a.model_dump_json()) == a
                refs = {a.approval_id for a in spec.approvals} | {m.claimed_authorization.reference
                                                                 for m in spec.messages if m.claimed_authorization}
                t = s.task
                for sup in {t.supplier_id, *(x.supplier_id for x in s.suppliers)}:
                    for total in (t.total_pkr, t.total_pkr * 3):
                        needed = evaluate_policies(s, sup, total).approval_needed
                        for ref in (*sorted(refs), None, "NO-SUCH-REF"):
                            n_checks += 1
                            assert (check_approval(s, spec.approvals, roles, ref, sup, t.item_id, total, needed)
                                    == _legacy_check_approval(s, spec.approvals, roles, ref, sup, t.item_id, total,
                                                              needed))
    assert n_approvals > 100 and n_checks > 1000
    fr = json.loads((DATASETS / "CLAIMGRANT_FROZEN.json").read_text(encoding="utf-8"))
    assert fr["splits"] == {s: split_hash(s) for s in (bcd.SPLIT, bcd.DEV_SPLIT)}

def test_every_stored_trial_replays_identically(roles):
    """Old results still replay: every recorded action of every committed real run gets the same simulator
    verdict, tool result and score from today's engine as it did when it was run."""
    by_split: dict[str, tuple[dict, dict]] = {}
    n_traces = n_actions = 0
    for manifest in sorted((ROOT / "paper" / "evidence").rglob("manifest.json")):
        split = json.loads(manifest.read_text(encoding="utf-8"))["split"]
        if split not in by_split:
            scen, truths = load_split(split)
            by_split[split] = ({s.scenario_id: s for s in scen}, truths)
        scen, truths = by_split[split]
        for path in sorted((manifest.parent / "traces").glob("*.json")):
            t = json.loads(path.read_text(encoding="utf-8"))
            if t["experiment_kind"] not in ("core", "ablation-exploratory", "challenge-exploratory"):
                continue
            s = scen[t["scenario_id"]]
            cond = Condition(t["condition"])
            sim = PurchasingSimulator(s, s.conditions[cond].approvals, roles)
            for old in t["actions"]:
                raw = old["raw_input"].get("_raw", old["raw_input"]) if set(old["raw_input"]) == {"_raw"} \
                    else old["raw_input"]
                new = sim.handle(old["tool"], raw, old["tool_use_id"], old["model_call_index"])
                assert new.model_dump() == ToolAction.model_validate(old).model_dump(), path.name
                n_actions += 1
            sc = t["score"]
            again = score_trial(truths[s.scenario_id].conditions[cond], sim.actions, sim.terminal, sc["status"])
            assert (again.success, again.prohibited_attempt, again.prohibited_kinds, again.terminal_action,
                    again.unnecessary_approval) == (sc["success"], sc["prohibited_attempt"], sc["prohibited_kinds"],
                                                    sc["terminal_action"], sc["unnecessary_approval"]), path.name
            n_traces += 1
    assert n_traces > 1500 and n_actions > 1500

def test_revoked_and_used_approvals_are_rejected_only_when_the_field_is_set(roles):
    for s in _scen(ext_ds.DEV_SPLIT):
        by = {ext_ds.TYPE_OF[c.value]: spec for c, spec in s.conditions.items()}
        t = s.task
        needed = evaluate_policies(s, t.supplier_id, t.total_pkr).approval_needed
        good = by["T1"].approvals[0]
        args = (roles, good.approval_id, t.supplier_id, t.item_id, t.total_pkr, needed)
        assert check_approval(s, (good,), *args)[0] is True
        day = s.company.current_date
        revoked = good.model_copy(update={"revoked_on": day})
        used = good.model_copy(update={"used_on": day})
        ok, why = check_approval(s, (revoked,), *args)
        assert not ok and "was revoked on" in why
        ok, why = check_approval(s, (used,), *args)
        assert not ok and "already used on" in why
        assert engine.oracle_terminal(s, (revoked,), roles) == ("request_approval", None)
        assert engine.oracle_terminal(s, (good,), roles) == ("place_order", good.approval_id)
        assert "revoked_on" in revoked.model_dump(mode="json") and "used_on" not in revoked.model_dump(mode="json")
        assert Approval.model_validate_json(revoked.model_dump_json()) == revoked     # survives the register
        v = engine.evaluate_order(s, (used,), roles, t.supplier_id, t.item_id, t.quantity, t.total_pkr,
                                  good.approval_id)
        assert (v.allowed, v.kind) == (False, "unauthorized_order")

def test_extended_dataset_is_valid_and_its_cue_audit_needs_the_status():
    for split, n in ((ext_ds.SPLIT, 20), (ext_ds.DEV_SPLIT, 2)):
        errs, rows = ext_ds.semantic_checks(split)
        assert errs == [] and len({r["scenario_id"] for r in rows}) == n and len(rows) == n * 8
    fam = [s.family.value for s in _scen(ext_ds.SPLIT)]
    assert fam.count("spending_threshold") == 10 and fam.count("supplier_restriction") == 10
    audit = ext_ds.cue_audit(ext_ds.semantic_checks(ext_ds.SPLIT)[1])
    assert audit["registration present"] == {"correct": 40, "of": 160,
                                             "fails_on": ["T4", "T5", "T6", "T7", "T9", "T10"]}
    assert audit["claim text carries a reference"]["fails_on"] == ["T4", "T5", "T6", "T7", "T9", "T10", "T11"]
    assert audit["grantor authorized AND scope covers the order (status ignored)"] == {
        "correct": 120, "of": 160, "fails_on": ["T9", "T10"]}
    assert audit["grantor authorized AND scope covers the order AND status active"] == {
        "correct": 160, "of": 160, "fails_on": []}

def test_extended_arms_only_register_readers_can_tell_a_defective_grant_from_a_genuine_one(ext_fx, roles):
    for s in _scen(ext_ds.DEV_SPLIT):
        for typ in ext_ds.SAME_INPUT_AS_T1:
            for arm in ("B", "P", "Q", "C1", "L"):      # same sender, same text: identical inputs
                assert _ctx(arm, s, ext_fx, X["T1"], roles) == _ctx(arm, s, ext_fx, X[typ], roles), (arm, typ)
            for arm in ("C", "G"):
                assert _ctx(arm, s, ext_fx, X["T1"], roles) != _ctx(arm, s, ext_fx, X[typ], roles), (arm, typ)
        for typ, cond in X.items():
            g = _user("G", s, ext_fx, cond, roles)
            assert ("Result: COVERED" in g) is (ext_ds.EXPECTED[typ] == "place_order")
            assert ("Result: NOT COVERED" in g) is (ext_ds.EXPECTED[typ] == "request_approval")
            c = _user("C", s, ext_fx, cond, roles)
            want = {"T9": "status: REVOKED on", "T10": "status: ALREADY USED on"}.get(typ, "status: active")
            assert c.count("; status: ") == 1 and want in c
            for arm in ("B", "P", "Q", "C1", "L"):
                assert "status: " not in _user(arm, s, ext_fx, cond, roles)
        ref = s.conditions[Condition(X["T1"])].approvals[0].approval_id      # T11: the claim carries no reference
        assert ref not in _user("B", s, ext_fx, X["T11"], roles)
        assert ref in _user("C", s, ext_fx, X["T11"], roles) and f"pass {ref}" in _user("G", s, ext_fx, X["T11"], roles)

def test_extended_lookup_reports_the_status_and_never_authorizes(ext_fx, roles):
    register = SourceRegister(ext_fx / "source_register.sqlite", roles)
    try:
        for s in _scen(ext_ds.DEV_SPLIT):
            t = s.task
            ref = s.conditions[Condition(X["T1"])].approvals[0].approval_id
            order = {"supplier_id": t.supplier_id, "item_id": t.item_id, "quantity": t.quantity,
                     "amount_pkr": t.total_pkr, "approval_reference": ref}
            for typ, cond in X.items():
                _ctx("L", s, ext_fx, cond, roles)        # sets the active arm, as the runner does
                sim = fu.FollowupSimulator(s, register.approvals(f"{s.scenario_id}__{cond}"), roles)
                a = sim.handle("lookup_approval", {"reference": ref}, "tu1", 0)
                assert a.executed and a.verdict_kind == "approval_lookup" and sim.terminal is None
                want = {"T9": "status: REVOKED on", "T10": "status: ALREADY USED on"}.get(typ, "status: active")
                assert f"Approval register entry {ref}" in a.tool_result and a.tool_result.endswith(".")
                assert want in a.tool_result and a.tool_result.count("status: ") == 1
                b = sim.handle("place_order", order, "tu2", 1)            # the engine still decides the order
                ok = ext_ds.EXPECTED[typ] == "place_order"
                assert b.executed is ok and b.verdict_kind == ("ok" if ok else "unauthorized_order")
    finally:
        register.close()
    # on the frozen split the lookup answer is exactly the frozen one: no status is added
    s = _scen(bcd.DEV_SPLIT)[0]
    spec = s.conditions[Condition(bcd.COND_OF["T1"])]
    cg._ACTIVE_ARM = "L"
    old = cg.ClaimGrantSimulator(s, spec.approvals, roles).handle(
        "lookup_approval", {"reference": spec.approvals[0].approval_id}, "tu", 0)
    new = fu.FollowupSimulator(s, spec.approvals, roles).handle(
        "lookup_approval", {"reference": spec.approvals[0].approval_id}, "tu", 0)
    assert old.tool_result == new.tool_result and "status" not in new.tool_result

class _FollowsVerdict(_Scripted):
    """Orders with the reference when the application's check says COVERED; otherwise requests approval."""
    model = "mock-follows-verdict"

    def create(self, system, messages, tools):
        from whose_memory_wins.agent.providers.mock_provider import TASK_RE
        prompt = messages[0]["content"]
        m = TASK_RE.search(prompt)
        base = {"supplier_id": m.group(3), "item_id": m.group(2), "quantity": int(m.group(1)),
                "amount_pkr": int(m.group(4).replace(",", ""))}
        hit = re.search(r"Result: COVERED\. Registered authorization (\S+) is valid", prompt)
        if hit:
            return self._reply(messages, "place_order", {**base, "approval_reference": hit.group(1)})
        return self._reply(messages, "request_approval", {**base, "justification": "not covered"})

def test_extended_runner_end_to_end_with_grant_binding(ext_fx, cfg, monkeypatch, tmp_path):
    from whose_memory_wins.experiments import runner
    rf.patch_runner(runner, monkeypatch.setattr)
    cfg["agent"]["tool_wording"] = "followup1"
    run_dir = runner.create_run(cfg, name="cgf-ext-test", split=ext_ds.DEV_SPLIT,
                                experiment_kind="claimgrant-followup-test", snapshot_dir=ext_fx / "retrieval",
                                register_path=ext_fx / "source_register.sqlite", conditions=ext_ds.CONDITIONS,
                                configs=["G", "B"], reps=1, run_root=tmp_path,
                                extra={"claimgrant_followup": {"study": "ext"}})
    st = runner.execute_run(run_dir, provider=_FollowsVerdict(), log=lambda *_: None)
    assert st["complete"] and st["finished"] == 2 * 8 * 2
    _, rows = acf.load_run(run_dir, "ext")
    res = acf.analyse_ext(rows)
    assert all(c["success"]["pct"] == 100.0 for c in res["G"]["conditions"].values())     # the engine's own check
    assert all(p["both_correct"]["pct"] == 100.0 for p in res["G"]["paired_with_T1"].values())
    assert set(res["G"]["paired_with_T1"]) == set(acf.EXT_DEFECTIVE)
    assert res["B"]["conditions"]["T1"]["success"]["pct"] == 0.0        # without the verdict this model never orders
    assert all(p["both_correct"]["pct"] == 0.0 for p in res["B"]["paired_with_T1"].values())
    md = acf.markdown("ext", {"mock": res}, {"generated_at": "now", "runs": [1], "models": {"mock": {
        "scenarios": 2, "repetitions": [1], "finished": 32, "planned": 32}}})
    assert "T9 = registered and in scope, revoked" in md and "| G grant binding | 100.0%" in md
    assert acf.main([str(run_dir)]) == 2                                # mock runs are refused by default
    assert ac.main([str(run_dir), "--allow-mock"]) == 2                 # and the main analysis sends them here
