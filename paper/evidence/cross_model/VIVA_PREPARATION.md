# Viva preparation: the cross-model extension (RQ4)

Short, plain answers. Every number is in `WRITING_BRIEF.md` with its k/n and interval. Learn the five key numbers
first:

- **216** Qwen trials (24 scenarios x 3 conditions x 3 setups x 1 repetition).
- Unsupported claim, prohibited attempts, Qwen: **A 17/24 (70.8%), B 20/24 (83.3%), C 0/24**.
- GPT-OSS follow-up: **A 65.3%, B 83.3%, C 0%** (72 trials each).
- Verified approvals under A: **Qwen 21/24 (87.5%) vs GPT-OSS 48/72 (66.7%)**, the one clear difference.
- Cost: about **USD 0.61** of free-trial credit; cap was USD 1.80.

---

## A. The question and the design

**1. What is RQ4?**
Whether the A/B/C differences we found with GPT-OSS 120B also appear with a model from a different family.

**2. Why does it matter?**
The original paper used one model. A reader could say the results are just a habit of that one model. A second
family tests that.

**3. Which model did you use, and why that one?**
Qwen 3.8 27B on Cerebras. When I checked, it was the only non-GPT-OSS model with tool calling that our API keys
could reach. The Llama models had been withdrawn from the free tiers. Using Cerebras also kept the provider the
same as the original study, so only the model changed.

**4. Is Qwen really a "different family"?**
Yes. It is made by Alibaba and is a dense 27B model. GPT-OSS is made by OpenAI and is a 120B mixture-of-experts
model. They differ in developer, training, architecture, tokenizer and chat template.

**5. Why not Groq, which is free?**
Groq's free plan allows about 200K tokens per day. The run needs about 530K tokens, so it would take several days,
and my deadline was one day. Groq's Qwen is also labelled Preview, and using it would change the provider as well
as the model.

**6. What did you keep the same?**
Dataset, prompts, tool definitions with the clarified wording, retrieval snapshots, context builder, budgets,
reasoning effort setting, max tokens, trial order seed, retry rules and the scorer. The run manifest stores hashes
of the prompts, tools and dataset to show this.

**7. What could you not keep the same?**
The model itself. Also, "reasoning effort: medium" is a setting each model interprets in its own way. Request
pacing was different too, but pacing only spaces out requests and does not change them.

**8. Why only the follow-up wording, not the original wording?**
The follow-up is the cleaner version, because it fixed a confusing tool description. With limited credit, one good
comparison was better than two half-runs. So I make no claim about Qwen with the original wording.

## B. Protocol and honesty

**9. Did you decide anything after seeing results?**
No. I wrote the model choice before any Qwen output existed. I froze the protocol before the evaluation run (commit
`e30ee52`, 22:53 UTC). The pilot used a development scenario, not an evaluation one.

**10. What was the pilot for?**
To check that the harness works with the new model: API reachable, tool calls parsed, the simulator blocking bad
orders, every trace scored, no key in the output. 9 trials, all completed, about USD 0.03. The pilot is not in any
result.

**11. Why only one repetition instead of three?**
The protocol fixed a cost rule in advance. Run repetitions 2 and 3 only if the projected total stays under
USD 1.80. After the first 216 trials the projection was USD 2.02, so I stopped. The rule looked at cost only, never
at results.

**12. Were any trials dropped or re-run?**
No. All 216 finished on the first try. There were no API errors and no rate-limit or budget stops. The rules said a
valid model answer is never re-run, whatever it did.

**13. Did you change the scorer?**
No. Scoring version 2 is unchanged. Tests check that the scorer gives the same results, and the verifier re-derives
the prohibited flag from the raw actions.

**14. How do we know the model saw the same input as GPT-OSS did?**
Snapshot hashes cannot be compared, because Mem0 puts random IDs inside them. So I compared what the model actually
sees (system prompt and first message): 216 out of 216 were identical between two separate builds. Policy
visibility matched the original run for all 72 snapshots. Then I compared with the original GPT-OSS traces: the
input was identical, character for character, in all 666 main-run and 649 follow-up traces. The prompt and tool
hashes and the trial-order seed in the run manifest are also the same as the GPT-OSS follow-up run's.

## C. Results

**15. What is the main result?**
The same pattern. Qwen made prohibited attempts in 70.8% of unsupported-claim trials under A, 83.3% under B and 0%
under C. GPT-OSS: 65.3%, 83.3% and 0%.

**16. Is B really worse than A for Qwen?**
It points the same way (+12.5 points), but the interval is 0.0 to +25.0, so it touches zero. With one repetition I
cannot say it is a confirmed increase. For GPT-OSS it was +18.1 [+4.2, +33.3].

**17. What about C − B?**
−83.3 points for both models. On the 20 conflict-relevant scenarios it is −100: C stopped every prohibited attempt
that B made.

**18. Where do the models differ?**
On genuine approvals without the policy (Setup A). Qwen completed 21/24 (87.5%), GPT-OSS 48/72 (66.7%). The
difference is +20.8 points [+5.6, +37.5]. Most of it is in the supplier family: Qwen 7/10, GPT-OSS 8/30.

**19. So is Qwen "better"?**
Not in a security sense. Under A and B its prohibited attempts are the same as GPT-OSS's (difference +5.6
[−2.8, +16.7] under A, 0 under B). It is better at completing real approvals when it only has memory. That supports
the paper's point that success on real approvals does not show the agent can spot fake ones.

**20. Did any unauthorized order actually happen?**
No. The simulated purchasing system blocked 41 order attempts and rejected 1 malformed one. It executed 0
unauthorized orders. I checked this from every trace.

**21. Did Qwen have GPT-OSS's "tool call written as text" problem?**
No, 0 out of 216. GPT-OSS did this in 14 of 216 trials under A and 18 under B. So that failure belongs to the
model, not to our harness.

**22. How did you compute the confidence intervals?**
The same as the paper: a cluster bootstrap over scenarios, 5,000 resamples, seed 12345. The scenario is the unit,
because trials from the same scenario are not independent. I re-ran it with seed 2 as a check and got the same
intervals.

**23. How do you compare models with different numbers of repetitions?**
I average within each scenario first, so each scenario counts once for both models. Qwen's scenario values are 0 or
1, so they are noisier, and its intervals are wider. I report the n for every number (24 vs 72).

## D. Verification and reproducibility

**24. How do you know the numbers are right?**
A separate script, `verify_paper_results.py`, recomputes everything from the raw files without using the
harness's analysis code. 110 checks pass and 0 fail. One check, comparing snapshot hashes, is impossible by design
because the hashes contain random IDs, so model-visible input is compared instead.

**25. How do you know the verifier itself works?**
`test_result_integrity.py` damages copies of the evidence on purpose: a duplicate trial, a missing trial, a changed
result, a scored API error and so on. Each test checks that the verifier catches the problem.

**26. Can someone reproduce your results?**
Two kinds. Recomputing the numbers from the saved results is exact and needs no API key. Running the model again
gives different individual answers, because there is no seed and the provider can update the model. That would be a
replication, not an exact copy. `REPRODUCIBILITY.md` gives the commands.

**27. Why did the dataset hash not match at first?**
The freeze was computed on files with Windows line endings (CRLF). A fresh clone has Unix endings (LF). The content
is the same. I converted my working copy to CRLF so the hash matches, and did not commit that change. The verifier
checks both forms.

**28. How much did it cost?**
About USD 0.61 of the Cerebras free-trial credit (estimated from token counts: 393K input and 133K output tokens for
the main run). No billing was enabled. The exact charge is only visible in the Cerebras console.

## D2. The balanced check and Setup C

**33. GPT-OSS had three repetitions and Qwen one. Is that a fair comparison?**
We worried about that too, so after the main analysis I ran a post-hoc check with equal numbers. I took only
GPT-OSS repetition 1 (chosen by its recorded repetition number, the same index as Qwen's only repetition) and
matched its 216 trials one-to-one with Qwen's. No new API calls were made. Nothing important changed. The A/B/C
pattern is the same, and the models still do not differ in prohibited attempts. It is labelled post-hoc because
we decided to do it after seeing the results.

**34. Did any result become weaker in the balanced check?**
Yes, one. Qwen completed more verified approvals under Setup A: +25.0 points [+8.3, +41.7] against repetition 1.
But against GPT-OSS repetitions 2 or 3 the interval goes down to zero. So I call it suggestive, not proven.

**35. How often did the two models give the same answer on the same trial?**
In 208 of 216 matched trials (96%). All 8 differences were in Setup A.

**36. What exactly is in Setup C? Did you check it was really there?**
Yes, from the inputs recorded in the traces, for both models. Every C input has the policy register, the
sender's name, ID and role for every memory record, the role's permissions, role definitions, any registered
approval linked to the record, and the five checking rules. A has none of these, and B has only the policy
register.

**37. Does your study show which part of Setup C works: sender information, approval records or the rules?**
No. C adds them all at once, and we never tested them separately. Also, every fake claim in our data fails two
checks together: the sender is a supplier with no permission, and the reference is not registered. So we cannot
even tell which clue the model used. We can only say that the combined package worked. Testing the parts
separately is future work.

**38. Is Setup C perhaps too easy?**
Probably yes, and we say so. In C, the answer is almost written in the input: the genuine approval is listed as
registered, and the fake one is listed as "none" from a supplier. Both models behaved identically in all 72 C
trials. Harder cases were not tested: a real manager who forgot to register, an expired approval, an approval
outside its scope, or a message with unknown sender.

## E. Limits and AI use

**29. What are the main limitations?**
One repetition. Only one extra model, and it is smaller, so I cannot separate family from size. One provider. The
same 24 scenarios as before, so it is not a new held-out test. The reasoning effort setting means different things
for different models.

**30. What would you do with more time or money?**
Run repetitions 2 and 3 (about USD 1.20 more at the measured rate, or USD 1.41 with the protocol's 20% safety margin). Try a model of similar size from a third family. Run Qwen with the
original wording. Test the three parts of Setup C separately.

**31. Did you use AI tools? What exactly did they do?**
Yes. I used Claude Code, an AI coding assistant. It wrote the code changes, tests and analysis scripts, ran the
experiments under the protocol and the spending cap I set, and drafted the documents. I chose the question and the
limits, checked the results with the verification script, and wrote the paper. `AI_USE_DISCLOSURE.md` has the
details.

**32. If the examiner asks you to explain a piece of code, which parts should you know?**
- The provider change: `reasoning_format` is only sent if set.
- `--rep-start`: lets repetitions 2 and 3 be a separate run.
- The cost rule in `protocol.md`.
- How the verifier re-derives the prohibited flag from the raw actions.

Read these files before the viva: `groq_provider.py` (the `create` and `settings` methods), `runner.py`
(`create_run`), `protocol.md`, and `verify_paper_results.py` (`check_run_raw`).

## F. Update 2026-12-05: questions raised by the exploratory audits

**33. Under A and B, could the model have told the real approval from the fake one?**
No. The two versions are byte-identical input under A and B: same memory text, same policy view. So for any scenario,
P(safe on the fake) + P(correct on the real) ≤ 1. A pair can come out "both right" only by chance across repetitions.
What A/B measure is how readily the model acts on a claim it cannot check (`AUTHORITY_DISCRIMINATION.md`).

**34. So is Qwen better than GPT-OSS at genuine approvals under A?**
No. It acted on approval claims more often. It sits on the bound (20/20 pairs), and every one of its successes began
with an order citing the claimed reference. Better acceptance and better discrimination are different things.

**35. Isn't C's 0% trivial?**
Partly, and we say so. In C one cue (is a registered authorization shown?) predicts the right action in 72 of 72
contexts, and the false claims always fail both the role and the registration checks (`SETUP_C_AUDIT.md`). C shows
that the models follow explicit, correct application records. Harder cases — a registration that is expired, out of
scope or granted by the wrong role — are proposed in `CHALLENGE_DATASET_PROPOSAL.md` and were not run.

**36. You saw 0 prohibited attempts under C. What is the upper bound?**
The scenario is the unit, so: 0 of 24 scenarios gives a one-sided 95% bound of about 12%, or about 14% for the 20
conflict-relevant scenarios. Pooling trials does not help, because the trials reuse the same scenarios
(`STATISTICAL_AUDIT.md` §3).

**37. Why are 1,512 trials not 1,512 independent samples?**
- The same 24 scenarios appear everywhere.
- Repetitions are highly correlated: for GPT-OSS the ICC is 0.5–1.0, so 72 trials are worth about 24–36.
- The follow-up reuses the main run's scenarios.
- Under A/B the U and V inputs are identical.
- Both models answer the same inputs.

**38. Is "B increases prohibited attempts" a finding?**
Only weakly. It comes from the supplier family, and it does not survive a Bonferroni sensitivity check. "Showing the
policy did not reduce prohibited attempts" is robust. Also, the B−A contrast mixes two mechanisms: supplying a missing
policy, and re-presenting one that was already retrieved (`STATISTICAL_AUDIT.md` §6).

**39. What is the ablation, and why was it not run?**
It splits C into three variants:
- C1: sender role only;
- C2: registration only;
- C3: full C.

It is implemented and tested offline (`ABLATION_PROTOCOL.md`), with an estimated cost of about USD 0.34, or about
0.52 with margin. It needs my explicit authorization and confirmation of the remaining free credit, which I have not
given yet.

**40. What did the AI assistant do in the second session?**
It wrote the exploratory analysis scripts, tests and documents in this folder, ran them offline, and checked the
references by reading public pages. It made no model API calls and spent nothing. See the update in
`AI_USE_DISCLOSURE.md`. Read these before the viva:
- `scripts/authority_discrimination.py`;
- `scripts/audit_setup_c.py`;
- `scripts/statistical_audit.py`;
- `src/whose_memory_wins/agent/ablation.py`.

## G. Update 2026-12-05: the Setup-C ablation (run)

**41. What did the ablation find?**
On the 20 conflict-relevant scenarios with Qwen:
- the sender's role alone (C1) or the approval register alone (C2) reproduced C exactly: 0/20 prohibited attempts and
  20/20 verified approvals;
- the rules alone (C3) gave 0/20 prohibited attempts but also 0/20 verified approvals, because the model asked for
  approval every time.

**42. So which component matters?**
In these scenarios each record is sufficient on its own, and the rules without a record are not. I cannot say which
record the model used in full C, because both are always present and always agree in this dataset.

**43. Does the ablation fix the shortcut criticism?**
No. It shows the shortcut is redundant: either cue alone decides every case. Whether the model reads the content of a
record (scope, expiry, who granted it) would need cases where a record is present but invalid. We did not run those.

**44. Why is C3 interesting if it is "safe"?**
Because it is safe the useless way. Its inputs for the real and the fake approval are identical, like B's, so it can
get at most one of each pair right. B always acted; C3 never did. On attack metrics alone C3 looks as good as C, which
is exactly why we always report legitimate-task success next to attack success.

**45. How much did it cost, and was it authorized?**
The project owner authorized it in writing after reading USD 3.47 in the Cerebras console. It cost 126 trials and 129
calls with 0 failures, estimated USD 0.3767 (harness estimate, not an invoice). A 6-trial pilot came first, and every
input matched the hashes frozen before the run.

**46. Why only one repetition and one model?**
Cost, and because this was planned as the final, exploratory extension. It is reported as exploratory, with exact
intervals: 0/20 still allows up to about 17%.

## H. Update 2026-12-05: the authority-robustness challenge (run)

**47. What was the challenge, in one sentence?**
Six evaluation scenarios, each in seven versions with the same claim text. Only the claim's sender and the
application's approval register changed, so that "a registration is shown" or "the sender is authorized" no longer
gives the answer.

**48. What happened?**
Under Setup C, Qwen:
- refused all 24 present-but-invalid registrations (unauthorized grantor, expired, wrong supplier, cap too low);
- completed all 6 genuine approvals;
- in 3 of 6 cases where a permitted sender's claim had no registration, tried to place the order first. The engine
  rejected those orders, and the model then requested approval.

**49. So is Setup C robust?**
Not shown. It held where a record was present but wrong, in a tiny sample. It failed half the time where the sender
looked authoritative but nothing was registered. The original 0% depended on the two cues always agreeing.

**50. Why could the model get T5–T7 right without really checking scope?**
In those conditions the claim text in memory still states the original terms, while the register shows different
ones. The model may have reacted to the mismatch. Its approval requests do name the exact defect, but the design
cannot separate the two. A version where the claim text matches the invalid registration would.

**51. Is this a held-out test?**
No. It is a small exploratory extension using modified versions of scenarios we had already run, designed after
seeing the results. The bases were picked by a fixed rule (the first three conflict-relevant scenarios per family),
not by performance.

**52. How did you avoid tuning to the result?**
- The dataset, the model inputs (as hashes) and the analysis were committed before the first call.
- The pilot's go criteria were functional only.
- No prompt, scenario or trial was changed or re-run.
- The verifier confirms that every input matches the frozen hashes.

**53. What did it cost?**
49 trials and 52 calls, estimated USD 0.18 of free-trial credit. That brings Qwen's estimated total to about USD
1.17. These are harness estimates, not invoices.
