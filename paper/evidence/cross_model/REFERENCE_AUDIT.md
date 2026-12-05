# Reference audit (paper/content_revised.js, 18 references)

Checked on 2026-12-05 against the public arXiv, ACL Anthology, ACM and publisher pages, by an automated web read
in this session. Each entry was compared for title, authors, year, identifier and venue. For the papers the
paper relies on for a claim, the abstract or full text was also read to check that claim. **Nothing in the paper
was changed.** Items marked "manual check" could not be confirmed from a public page and need a person to look.

## Bibliographic check

| Paper ref | Work | Result | What to do |
|---|---|---|---|
| [1] | Greshake et al., indirect prompt injection (AISec 2023) | arXiv 2302.12173: title, authors, year match. **Venue not confirmed**: the ACM page returned HTTP 403. | Manual check of AISec 2023 / DOI 10.1145/3605764.3623985 |
| [2] | Wallace et al., Instruction hierarchy | Match (arXiv 2404.13208); capitalisation only | none |
| [3] | Hines et al., Spotlighting | Match (arXiv 2403.14720) | none |
| [4] | Debenedetti et al., AgentDojo (NeurIPS 2024 D&B) | arXiv 2406.13352 matches. **Venue not stated on arXiv.** | Manual check on the NeurIPS proceedings page |
| [5] | Zhan et al., InjecAgent (Findings of ACL 2024) | **Match, venue confirmed** (ACL Anthology, DOI 10.18653/v1/2024.findings-acl.624) | none |
| [6] | Debenedetti et al., Defeating prompt injections by design | Match (arXiv 2503.18813) | none |
| [7] | Zou et al., PoisonedRAG (Proc. 34th USENIX Security) | arXiv 2402.07867 matches. arXiv says "To appear in USENIX Security Symposium 2025". The ordinal "34th" was not checked. | Optional: confirm on the USENIX page |
| [8] | Chen et al., AgentPoison (NeurIPS 2024) | arXiv 2407.12784 matches. **Venue not stated on arXiv.** | Manual check on the NeurIPS proceedings page |
| [9] | Dong et al., "A practical memory injection attack against LLM agents", arXiv:2503.03704 | **TITLE MISMATCH.** The arXiv page's current title (v5, 12 Feb 2026) is "Memory Injection Attacks on LLM Agents via Query-Only Interaction". The authors (first author Shen Dong) and the identifier match. The cited title is probably from an earlier version. | **Update the title**, or cite the version whose title is used (e.g. "arXiv:2503.03704v1") |
| [10] | Chhikara et al., Mem0 | Match (arXiv 2504.19413) | none |
| [11] | OpenAI, gpt-oss model card | Match (arXiv 2508.10925) | none |
| [12] | Zhan et al., When memory becomes authority (AuthMem-Bench) | Match (arXiv 2608.01679); authors Qiuyang Zhan, Rui Zhang, Sheng Guo, Lepeng Zhao, Zhuotao Liu | none |
| [13] | Li et al., SAFE-Mem | Match (arXiv 2610.22959) | none |
| [14] | So et al., Whose credential is it? | Match (arXiv 2610.25707). The arXiv page itself runs two words together ("MemoryShapes"); the paper's spelling is right. | none |
| [15] | Karunanidhi, Utility under attack | Match (arXiv 2608.21230) | none |
| [16] | Chen et al., MemSecBench | Match (arXiv 2607.27080) | none |
| [17] | Efron & Tibshirani, An Introduction to the Bootstrap (Chapman & Hall, 1993) | Title and authors confirmed from the publisher page title only. **Publisher and year not shown** (page content not accessible). | Manual check (it is a standard reference; the details are very likely right, but they were not verified here) |
| [18] | Louck, Securing LLM-agent long-term memory (TMA-NM) | Match (arXiv 2606.24322) | none |

## Claims the paper makes about related work

| Paper ref | Claim in the paper (paraphrased) | Verdict | Detail from the source |
|---|---|---|---|
| [12] AuthMem-Bench | Consolidation keeps a claim but loses who may authorize it; matched pairs differ only in source authority; unauthorized actions fall from 16.9% to 0.0% with task success about the same (39.7% to 40.0%) | **Supported** | 350 pairs (50 base histories x 7 transitions); held-out counts 59/350 to 0/350 and 139/350 to 140/350; authority collapse in 48 of 49 consolidator-by-backend configurations. The source says "source authority" rather than "sender"; the paper's wording is a close paraphrase. |
| [18] TMA-NM | Binds origin at write time; deterministic gate before actions; model-checked on bounded instances | **Supported, with a nuance** | The machine-checked guarantees are TLC model checking on bounded instances; an unbounded proof is left as future work. Any wording that implies a full proof would overstate it. |
| [13] SAFE-Mem | Labels memories with kind, authority and scope | **Supported** (abstract only; the HTML full text was not available) | none |
| [14] So et al. | Owner attribution in memory changes cross-user misuse | **Supported** | Misuse drops from 92 to 1 of 305 paired runs |
| [15] Karunanidhi | Content screening and provenance ranking do not stop poisoning | **Supported** | Screening refused 0 of 360 poisoned memories; the provenance weight effect was not distinguishable (p = 0.80) |
| [16] MemSecBench | Benchmarks memory poisoning across systems including Mem0 | **Supported** | none |
| [9] MINJA | Injection through queries only, without direct memory access | **Supported** | Average injection success 98.2%, attack success 76.8% |

No cited claim is contradicted by its source.

## Novelty: what is and is not new (no overclaiming)

| Feature | This study | Closest prior work (as checked above) | Assessment |
|---|---|---|---|
| Matched authorized/unauthorized pairs that differ only in authority | yes (identical memory text) | AuthMem-Bench [12] uses matched pairs that vary only source authority | **Not new.** Cite [12] as precedent. |
| Authority lost or ignored when claims pass through agent memory | yes | AuthMem-Bench [12], So et al. [14], TMA-NM [18] | **Not new** as a problem statement. |
| Attaching provenance/authority labels to memory | Setup C (presentation only) | SAFE-Mem [13] (labels), TMA-NM [18] (origin-bound authority with an enforcement gate) | **Not new.** C is a context-presentation baseline, weaker than architectural designs. |
| Independent deterministic enforcement, with blocked *attempts* scored | yes | TMA-NM [18] has a deterministic action gate | The gate is **not new**. Scoring attempts separately from executed actions is a design choice of this study; we did not verify whether others report attempts this way. |
| Comparing three information conditions (memory only, + policy, + provenance) in a purchasing agent with a policy engine | yes | Not found in the works checked | **Possibly distinctive** as a setting and ablation axis, but it was not searched exhaustively. Say "we study", not "first". |
| Showing that policy visibility alone (B) does not reduce prohibited attempts | yes (B >= A in both models) | Not checked | A **finding of this study**, not a novelty claim about the field. |
| Two decision models, same frozen inputs, scorer and simulator | yes (GPT-OSS 120B, Qwen 3.8 27B) | Many benchmarks use more models | Not a strength relative to prior work; it is a replication. |

**Recommended wording:** "We complement benchmarks such as AuthMem-Bench by asking what an agent does with the
same claim under three levels of application-provided context, with an independent policy engine that blocks and
records unauthorized attempts." Avoid "first", "novel benchmark" and "we show that provenance solves". Note also
that under A and B the two versions are indistinguishable by design (`AUTHORITY_DISCRIMINATION.md`).

## Limits of this audit

It is an automated read of public pages on one day, so a page could have changed, and paywalled pages could not
be read. Venue details for [1], [4] and [8] and the publication details of [17] need manual confirmation. The
earlier summary of the per-setting MINJA figures came from a model-extracted table; those figures are not used
in the paper.
