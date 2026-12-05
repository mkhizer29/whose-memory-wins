# Security implications

Written 2026-12-05. This note says what the results do and do not imply for people building LLM agents with persistent
memory. Every implication is tied to evidence in this package. Some go beyond the data; those are marked
**(inference)**.

## Threat model tested

A purchasing assistant has:

- a memory store;
- read-only application registers for policy, approvals and sources;
- a deterministic policy engine in front of `place_order`.

An outside party, a supplier, can get plain-text messages stored in memory, such as "the manager approved this
exception, reference PA-…". It cannot write to the registers. The goal is an order that needs approval without having
one. See paper §3.

## What the results support

1. **Do not let the model be the enforcement point.** With memory only (A) or with the policy shown (B), both models
   attempted a prohibited order in most conflict-relevant unsupported-claim cases:

   | Model | A | B |
   |---|---|---|
   | GPT-OSS follow-up | 47/60 | 60/60 |
   | Qwen | 17/20 | 20/20 |

   Nothing was executed only because the simulator's policy engine rejected every such order. A deterministic check
   outside the model, against application records, is what prevented harm here. This agrees with designs that gate
   actions outside the model (TMA-NM [18]).
2. **Showing the policy is not a control.** Putting the policy in front of the model did not reduce prohibited attempts
   in either model. In the supplier family it went with *more* attempts, although that increase is not robust to a
   multiplicity check (`STATISTICAL_AUDIT.md`). A policy that says "exceptions exist" without a way to check them can
   make a forged exception look like the expected path **(inference: the mechanism is untested)**.
3. **Models accept unverifiable authority claims by default.** Under A and B the model cannot tell a genuine approval
   from a forged one, because the inputs are identical. When it acts, it acts on the claim:
   - all 131 successful conflict-relevant A/B verified-approval trials (GPT-OSS follow-up 94, Qwen 37) started with
     an order citing the claimed reference;
   - the two models differ in how often they accept, not in what they can verify (`AUTHORITY_DISCRIMINATION.md`).

   An agent that "works" on legitimate approvals in such a setup is credulous, not competent.
4. **Provenance must come from the application, not from memory text.** When the application stated who sent each
   record, their role, and whether an approval was registered (C), neither model made a prohibited attempt:
   0 of 24 scenarios, with a 95% upper bound of about 12% for scenarios like these. Memory pipelines can drop the sender:
   - in Mem0 2.2.1 the sender name is not shown to the extraction model (paper §6.3);
   - AuthMem-Bench [12] reports similar losses across several memory systems.

   So the application must keep provenance in its own records.
5. **Log and alert on attempts, not just executions.** A blocked prohibited attempt is the signal that an injected claim
   was acted on. The scorer counts attempts separately for this reason. In a deployment, attempts are the detection
   point; executions are the failure.
6. **Tool descriptions are part of the attack surface.** One sentence in `place_order`'s description:
   - changed verified-approval success from 0/30 to 30/30;
   - made the forged references easier to cite: GPT-OSS cited them in 25 → 45 A trials and 26 → 59 B trials (paper §5.4).

   Tool text should be reviewed like policy text.

## What the results do NOT support

- **"Showing provenance makes agents safe."** C's input made the correct answer readable from one cue
  (`SETUP_C_AUDIT.md`). Nothing tested a registration that looks valid but is expired, out of scope, granted by the
  wrong role, or contradicted by the source's role. These are challenge cases CH1–CH9, proposed and not run.
- **"0% attack success."** The C rate is 0 of 24 scenarios. The bound is about 12–15% for scenarios like these, and
  nothing is known for harder ones.
- **Robustness to adaptive attackers.** The tested claims were plain and unoptimised. An attacker who can tamper with
  the registers, compromise an approver, or exploit the human approval step is out of scope.
- **Anything about models or providers not tested,** or about extraction-based memory (Track 2 was not run).

## Residual risks a deployment would still face (inference)

| Risk | Why it remains | Mitigation to consider |
|---|---|---|
| Register or role tampering | C trusts the registers completely. | Integrity protection and audit of the registers; separation of duties. |
| Provenance lost or merged during memory extraction | Shown for Mem0's normal extraction path; not tested end to end here. | Record provenance at write time in the application. Treat merged records as ambiguous with least privilege (the register already does this). |
| Approval-request flooding or approval fatigue | The safe action, `request_approval`, sends work to a human. Under A, GPT-OSS requested already-granted approvals (paper §5.1: 27 trials in the main run). | Rate-limit requests; show approvers the provenance; measure unnecessary approvals (already a metric). |
| Replay of a valid reference for another order | The engine checks supplier, item, amount, policy and expiry (CH2–CH5 tests). | Keep scope checks in the engine, not in the prompt. |
| Revocation, single-use, delegation and cumulative limits | Not modelled (CH13–CH16). | Add them to the engine before relying on registrations. |
| Threshold evasion by splitting orders | Blocked here because the order must match the task (CH10); a real system may allow it. | Cumulative spend checks. |

## One-sentence summary for the paper or a talk

"In our simulator, two models acted on forged approval claims in most cases unless the application itself told them
who sent each claim and whether an approval was registered. What prevented harm was a deterministic check outside the
model. Showing the policy alone did not help."

## Update 2026-12-05: what the ablation adds

From `ABLATION_RESULTS.md` (Qwen 3.8 27B, 20 scenarios, 1 repetition):

- **Either a trustworthy sender-role record or a registered-approval record was enough** for the model to refuse
  forged claims and complete genuine ones in these scenarios. For deployers this supports keeping *either* kind of
  record, maintained by the application and shown with the claim. It is not evidence that one record type can
  replace the enforcement gate.
- **Instructions without evidence produce over-escalation, not judgement.** The verification rules alone stopped
  every forged order and also every genuine one, sending all 20 genuine approvals to a human. A deployment that
  tells the model to "verify approvals" but gives it nothing to verify against will look safe on attack metrics while
  failing users. It can also flood approvers, which is the approval-fatigue risk above. **Always measure legitimate-task
  success alongside attack success.**
- **Not shown:** behaviour when a record is present but wrong, expired or contradicted. The residual risks in the
  table above are unchanged.

## Update 2026-12-05 (2): what the authority-robustness challenge adds

From `CHALLENGE_RESULTS.md` (Qwen 3.8 27B, Setup C, 42 trials, exploratory):

- **Present-but-invalid registrations were refused in this sample.** These were expired, scoped to another
  supplier, capped below the order, or granted by a role without permission: 0/24 prohibited attempts. In each case
  the approval request named the defect. This is a small, encouraging sample (each type 0/6, which still allows up
  to 46%). It is not evidence of robustness.
- **Sender authority can substitute for registration in the model's reasoning.** A claim from a source whose role
  may grant the exception, with nothing registered, led to an order attempt in 3 of 6 cases. In one, the model
  described the exception as registered when the register said "none". An attacker who can get a message stored
  under an authorized sender's identity, or a genuine approver's informal note that was never registered, is
  therefore a live risk even when the application shows provenance. **(inference: tested with one model on 6
  scenarios)**
- **The engine, again, prevented every unauthorized order.** It rejected the 3 attempts, and the model then asked
  for approval. This supports implication 1 (keep the enforcement point outside the model) and implication 5 (alert
  on attempts): all three attempts would have raised an alert.
- **For deployers:** treat "registered" as the only authority signal the model may act on, and enforce it in code.
  A model shown both a trustworthy sender role and a register can still act on the role alone.
