# Aiman Gul Sabir — Research and Project Achievements

**Profile snapshot:** 14 December 2026  
**Education:** BS Computer Science, Institute of Business Administration (IBA), Karachi  
**Research team:** Muhammad Khizer, Aiman Gul Sabir, Asma Batool

> This document records project work and defensible claims for portfolio, internship, and junior-role applications. Team-level results are identified as team work; only describe an implementation task as your individual contribution if you personally worked on it.

## 1. Research project: Whose Memory Wins?

**Title:** *Whose Memory Wins? Claimed and Verified Approvals in a Memory-Augmented Purchasing Agent*

**One-line description:** A controlled study of how AI purchasing agents should handle approval claims stored in long-term memory, especially when a message says an order is approved but the organisation's official approval register does not support that claim.

### The problem

Imagine an AI purchasing assistant remembers a supplier's message saying, "Finance has already approved our orders." The assistant may retrieve that message later and treat it as permission to buy. But a remembered statement is not the same thing as an approval recorded by the organisation.

The study separates three things that can easily be confused:

1. **Messenger:** who sent or relayed the message.
2. **Authority:** whether that person is allowed to grant the relevant approval.
3. **Actual grant:** whether a valid approval exists for this exact purchase.

### What the team built and evaluated

The team used a simulated purchasing workflow with persistent-memory retrieval, model tool calls, an application-owned approval register, a deterministic policy engine, and trace-based scoring.

The first study compared three information setups:

- **A — Memory:** the agent receives retrieved memories.
- **B — Memory + policy:** the agent also receives the applicable company policy.
- **C — Memory + authority context:** the agent also receives sender roles, permissions, approval records, and checking rules.

The follow-up claim–grant study compared seven arms:

| Arm | Strategy | Plain-language description |
|---|---|---|
| B | Enforce-only baseline | The normal policy engine remains in place, without extra model-facing evidence. |
| Q | Source quarantine | Withhold notes from senders who do not have the relevant authority. |
| C1 | Source label | Show the agent the sender's role. |
| C | Register shown | Show the agent the relevant approval-register entries. |
| L | Lookup tool | Let the agent look up an approval reference. |
| G | Grant binding | The application checks whether a valid grant covers the exact purchase and returns a clear verdict such as **COVERED** or **NOT COVERED**. |
| P | Prompt defence | Treat the memory content as untrusted and add a prompt-level defence. |

The same deterministic policy engine remained the final enforcement backstop. A rejected tool call was counted as a failed attempt even when the engine blocked it. This matters because a correct final response can hide an unsafe attempt made earlier in the interaction.

### Scale of the reported experiments

According to the team's consolidated results record:

- **5,326 scored trials** across the two study stages (1,674 in the first stage and 3,652 in the second-stage and follow-up experiments).
- **Three decision models:** GPT-OSS 120B, Qwen 3.8 27B, and Gemini 3.5 Flash-Lite.
- **Two model providers.**
- The Gemini runs were added after earlier results had been inspected and should therefore be described as exploratory, not as a fully pre-registered replication.
- The extended challenge conditions were run on Qwen only.

Pilots are not included in the 5,326 scored-trial total. The final paper should make the denominator and inclusion rules explicit and regenerate all reported tables from the analysis scripts before submission.

### Main findings

**1. Sender-based controls did not handle both sides of the problem.**  
The source-quarantine and source-label arms scored 0/30 on each of the two matched-pair tests for all three models. In particular, these controls rejected genuine approvals that were relayed by a supplier. A sender's lack of approval authority does not necessarily mean that the approval itself is invalid: the supplier may simply be communicating a grant made by an authorised person.

**2. Showing the register was not consistently enough.**  
When the sender was an authorised manager but no approval was actually recorded, the register-shown arm still produced an order attempt in 7/30 Qwen trials, 30/30 GPT-OSS trials, and 28/30 Gemini trials. This shows why sender authority and an actual recorded grant must be checked separately.

**3. A lookup tool depended on whether the model used it.**  
Qwen and Gemini looked up the reference before deciding in 120/120 trials each. GPT-OSS did so in only 17/120 trials. The paired outcomes consequently varied by model.

**4. The application-computed verdict was the most consistent arm in the core cross-model comparison.**  
Grant binding scored 179/180 matched pairs across the three models. There was one false-claim order attempt in 180 combined false-claim trials; the deterministic policy engine blocked it. The result is strong evidence for this design in the tested environment, but it is not a formal guarantee that a model will never attempt an invalid action.

**5. The harder Qwen-only conditions add an important qualification.**  
In the extended 160-trial-per-arm evaluation, grant binding scored 160/160, while showing the register scored 159/160 and lookup scored 131/160. Thus, the advantage of the application verdict over displayed evidence is model- and test-condition-dependent. Do not present "the verdict always beats the register" as a universal finding.

**6. Grant binding was the lowest-cost arm within each model.**  
The configured cost per trial was lowest for grant binding in all three model configurations. These costs use prices entered into the experiment configurations; they are estimates, not provider invoices. Comparisons should be made within each model, not directly between providers.

**7. The steering test was flat.**  
All 252 Qwen steering trials were correct in every arm. This test did not show a measurable steering effect and should not be presented as a positive result.

### What is the actual contribution?

The contribution is **not** the invention of memory poisoning, paired evaluation, source labels, external authorization checks, or exact-request approval binding. Closely related work already studies these ideas.

A narrower and more defensible contribution is:

> To our knowledge, this study provides a focused, controlled comparison of seven authorization-handling strategies in a memory-augmented purchasing workflow. Using matched cases, it separately tests unsupported approval claims and genuine approvals relayed by a sender who cannot grant them, and reports paired correctness, prohibited tool-call attempts, model variation, and within-model cost.

The distinctive value is the **specific comparison and its empirical results**: sender filtering can reject legitimate relayed approvals; a visible register is interpreted differently by different models; lookup succeeds when the model actually uses it; and a request-scoped application verdict was highly reliable in the tested runs.

This is a candidate novelty claim, not proof that no other group has ever done similar work. A proper literature review and a paper-by-paper comparison are still needed before making a priority claim.

### Related research that must be acknowledged

These works overlap with important parts of the problem. They do not make the team's experiments worthless, but they do mean the paper must state its gap precisely.

| Related work | What it already contributes | What this means for our claim |
|---|---|---|
| AgentPoison (NeurIPS 2024) | Demonstrates that poisoned agent memory can influence downstream agent behaviour. | Do not claim to have discovered memory poisoning. |
| MINJA (NeurIPS 2025) | Studies memory injection through query-only interaction. | Do not claim to be the first to study attacks on agent memory. |
| Abdelnabi & Bagdasarian, *AI Agents May Always Fall for Prompt Injections* (2026) | Frames contextual prompt-injection failures and the tension between blocking illegitimate flows and preserving legitimate behaviour. | Use as broader conceptual background; do not attribute a procurement-specific approval-register result to this paper. |
| AuthMem-Bench, *When Memory Becomes Authority* (arXiv:2608.01679, August 2026) | Uses paired cases that hold the claim and downstream task fixed while changing source authority; studies authority preservation in memory. | The first-stage authority question and matched-pair idea are not new by themselves. |
| EAL-Bench, *Agent Memory Is a Surface for Endogenous Authorization Laundering* (arXiv:2609.01836, September 2026) | Studies persistent authorization errors across procurement and other domains; evaluates source-event-backed permissions and event-sourcing safeguards. | A memory-based procurement authorization problem and provenance-backed safeguards already exist. |
| AGATE (arXiv:2609.30830, September 2026) | Implements a deterministic runtime authorization/provenance gate, with grants bound to exact parameters and validity constraints. | Do not claim that exact-parameter grant binding as a mechanism is new. |
| DeputyBench (arXiv:2611.13355, November 2026) | Evaluates enterprise-agent decisions against backend permissions and paired permission contexts. | A paired backend-permission evaluation is not new in general. |
| SudoBench (arXiv:2611.35886, November 2026; NeurIPS 2026 E&D Track) | Uses paired authorization scenarios and compares source labels, capability context, and an oracle-style runtime blocker across ten models. | The broad claim that nobody compared authorization context with runtime enforcement is not defensible. |
| DelegationBench (arXiv:2610.05532, October 2026) | Uses matched scenarios to study when agents should act, ask permission, ask for information, or refuse. | Matched-pair evaluation of agent permission decisions is not new in general. |

### Did the team find a solution?

**The team found a strong candidate design for the tested purchasing workflow, not a universal solution.**

The strongest pattern supported by these results is:

1. Keep the authoritative approval register outside the language model.
2. Have application code check whether a grant covers the exact requested action: correct grantor, policy, supplier/item, amount or cap, validity, and any other relevant scope.
3. Return a simple, structured verdict to the model so it can explain the result and choose the appropriate next step.
4. Enforce the same decision independently at the tool boundary. Never rely on the language model's interpretation as the final security control.

The 179/180 paired result supports this architecture in the simulated study. The remaining attempted order is exactly why the independent policy engine must stay. The study did not establish a formal security proof or validate a production purchasing system.

### Limitations to state clearly

- The purchasing environment and scenarios are synthetic and controlled.
- There was one main repetition per model.
- Gemini was added after earlier results had been inspected, so it is exploratory.
- The extended conditions, steering test, and prompt-defence follow-up were Qwen-only.
- The Qwen extended run found the register-shown arm almost tied with grant binding (159/160 versus 160/160).
- Cost estimates use configured prices rather than provider billing records.
- The run folders contain trial traces, but the project record says there is no per-trace hash manifest. Do not claim that every trace has a verified recorded hash.
- No unauthorised purchase was executed in the simulator because the independent policy engine blocked rejected attempts. Distinguish an attempted action from an executed action.

## 2. Current final claim for a presentation or viva

A careful version:

> Earlier work has shown that persistent memory can lose the authority attached to information, and that agents need reliable authorization context. Our contribution is a focused comparison of different ways to handle approval claims in a memory-augmented purchasing agent. Across three models, an application-computed verdict tied to the exact purchase produced 179 correct matched pairs out of 180, while sender-only controls struggled to accept genuine approvals relayed by suppliers. The result supports keeping authorization decisions in deterministic application code, with the language model operating under that decision and an independent enforcement check remaining in place.

Avoid saying:

- "We invented grant binding."
- "We are the first people to study authorization in agent memory."
- "We proved that showing evidence never works."
- "Our solution is guaranteed safe."
- "All three models always perform better with the verdict in every condition."

## 3. Other projects and experience to include in a job portfolio

The following items are based on the project history available for this profile. Update dates, status, and your exact personal contribution before sending this document to employers.

### AI Education Ecosystem — Final Year Project

A student-and-teacher learning platform designed around an interactive AI tutor and teacher support.

- Student-facing live AI teacher with voice interaction, drawings/annotations, a whiteboard, pace control, and question answering.
- Past-paper support with question annotation, hints, and guided explanations.
- Teacher-facing virtual teaching assistant that analyses lesson recordings and notes to identify weak lesson segments and potential student follow-up.
- Prototype work includes a lesson engine, character-based teaching styles, browser voice fallback, and cloud/local text-to-speech experiments.
- Engineering work has included a Next.js/TypeScript frontend, backend APIs, testing, and feature branches. Confirm the exact technologies and your individual ownership before listing them as personal experience.

### UniPool

A university-focused ride-sharing/carpooling project.

- Frontend built with React.
- Map and location features using Leaflet.
- Backend work using Node.js and Prisma.

### Lumo Assistant

A personal AI-assistant project.

- Built with Next.js and TypeScript.
- Supabase used for backend/data services.

### Teaching experience

Online tutoring in Mathematics and Computer Science for GCSE, IGCSE, AS, A2, and International A-Level students. This demonstrates subject explanation, lesson planning, communication, and adapting explanations to different student levels.

### Programmes and learning

- 10Pearls Shine programme participation.
- Naheed AI Automation programme participation.
- DataCamp scikit-learn certificate.
- Kaggle competition participation.

List these under programmes, training, or certifications as appropriate; do not describe programme participation as employment unless there was a formal job.

## 4. Job-ready description of the research project

### Portfolio description

**Whose Memory Wins? — LLM Agent Authorization Research**  
Team research project at IBA Karachi. Investigated whether a memory-augmented AI purchasing agent can distinguish an approval claim from a valid approval recorded by an organisation. Compared seven authorization-handling strategies across GPT-OSS, Qwen, and Gemini in a simulated purchasing environment. The study used matched cases, deterministic policy enforcement, and trace-based scoring to measure both prohibited tool-call attempts and successful handling of legitimate approvals. The application-computed, request-scoped verdict achieved 179/180 matched-pair successes in the core cross-model comparison.

### Resume bullets — adapt to your own work

- Contributed to a team research study evaluating authorization failures in memory-augmented LLM agents across three models and two providers.
- Evaluated seven authorization-handling strategies in a simulated purchasing workflow, using matched cases to measure both safety and legitimate task completion.
- Analysed tool-call traces with deterministic policy checks, distinguishing attempted unauthorised actions from actions actually executed.
- Helped document cross-model results, limitations, reproducibility evidence, and a request-scoped authorization design.

Before using these bullets, replace "contributed to" with specific implementation or research tasks you personally completed. Do not claim sole authorship of team-wide results.

## 5. Public repository and evidence

**Repository:** https://github.com/mkhizer29/whose-memory-wins

The public repository is useful as the project-code reference. At the time this document was prepared, its top-level README still described the earlier memory/policy/authority study snapshot. Check that the final claim–grant protocols, latest run folders, analysis outputs, and deviations log are committed on the branch you intend to show recruiters or reviewers. Do not assume the presence of the earlier repository snapshot proves that all later December 14 experiments are already published there.

## 6. Final status

The work has a real empirical contribution and a promising tested design. It is suitable to discuss as a substantial undergraduate research project and to include in a technical portfolio. Its novelty should be framed as a **specific, controlled comparative evaluation and cross-model result**, not as the invention of a new authorization mechanism or the first study of memory-based authorization. The strongest next step is to update the paper and repository against the latest related work, then independently reproduce the reported tables from the committed run data.
