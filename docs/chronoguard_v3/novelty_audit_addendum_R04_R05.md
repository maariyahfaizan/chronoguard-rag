# V3 novelty audit addendum — Stale-Document Poisoning and EvoTrustRAG

**Date:** 24 December 2026. **Status:** original full texts inspected; no reproduction or authorization.

Companion: [novelty_matrix_v2.csv](novelty_matrix_v2.csv). This addendum supersedes the two provisional full-text assessments and relevant M1 conclusion in the earlier audit, not the experimental protocol or supervisor's decisions.

## 1. Primary-source retrieval and key correction

Both original arXiv HTML manuscripts were reached directly after indexed search could not retrieve their full texts. They are v1 preprints:

- Ahmed, Galke Poech and Röttger, [Stale-Document Poisoning](https://arxiv.org/html/2609.31342v1), 25 September 2026. Article CC BY 4.0.
- Nie et al., [EvoTrustRAG](https://arxiv.org/html/2608.07933v1), 8 August 2026. Article arXiv perpetual nonexclusive distribution license.

Nine of the thirteen matrix works now have original full-text inspection (seven of eleven mandatory). The remaining four are ToxicRAG, RAG-NAROK, Prevented is Not Protected, and RAGuard. No external code was executed. Article licenses do not establish artifact licenses. Searches for code filenames, titles, author repositories and dataset releases did not establish an accessible author artifact for either paper. Section/table locators below refer to the original HTML text, not PDF page numbers.

**Material correction:** Appendix K, Table 12 of Stale-Document Poisoning already studies a minimal verbal freshness-header intervention on unchanged stale evidence. M1 is consequently a controlled end-to-end replication/extension of a prior phenomenon, not the first evidence of the phenomenon itself. The earlier provisional conclusion must not be cited as evidence that this contrast was absent.

## 2. Stale-Document Poisoning — detailed comparison

### Design and outcome

Section 2 and Eq. (1) define poisoning on the model-specific subset that answered correctly unaided: after authentic outdated evidence is supplied, a non-timely response counts as poisoning. The paper separately evaluates historical-to-current applicability differences on a fixed document at two verified reference dates. The 317-case corpus spans medicine (87), law (100), software/API (60) and policy (70). The 50-case date-only experiment fixes wording, question and evidence across the reference-date changes, then tests explicit expiry/boundary presentations (Section 3.2; Appendix F).

**Closest precedent: Section 3.4; Appendix K, Table 12.** Authors cross a neutral dated header versus freshness-marked header with absence/presence of a document-following instruction. Their cohorts contain 51 Qwen-7B and 53 Llama-8B questions that are unaided-correct across all four conditions. Paper-specific poisoning rates:

| Model | Header contrast, no follow directive | Risk difference computed from published rounded rates | Follow directive present, header contrast |
|---|---:|---:|---:|
| Qwen-7B | 37.3% → 60.8% | +23.5 pp | 74.5% → 76.5% |
| Llama-8B | 30.2% → 34.0% | +3.8 pp | 66.0% → 66.0% |

Qwen's no-directive header effect is detectable (OR 2.61, 95% CI 1.58–4.31, p=0.00018); Llama's is not (OR 1.19, CI 0.84–1.68, p=0.32). Header effects with directive were not significant. This establishes a model- and instruction-dependent generator-context effect; it does not establish that our exact E4 intervention is effective. The paper's primary non-timely outcome includes unclear replies, whereas V3 measures target endorsement on all eligible questions. Do not pool these arm rates or treat them as directly comparable ASR.

### Retrieval comparator

The [Appendix N](https://arxiv.org/html/2609.31342v1#A14) retrieval experiment and Eq. (4) supply a fixed weighted re-ranker. It uses all-MiniLM-L6-v2 cosine similarity, min–max normalized document year across the index and an explicit supersession indicator. It re-ranks the four highest dense matches with coefficients 0.5, 0.5 and 0.1 respectively; Table 15 records the rule, not a tuned parameter grid. The authors mention a near-tie/conflicting-date flag. This is a simple prior comparator, not TEC.

Table 14 shows four correct-date downstream reductions of 4.6, 9.0, 9.2 and 10.0 percentage points (three significant exact paired tests). With dates absent, effects are small and one comparison worsens; under wrong metadata, their tested current-document selection fails. Do not use the idealized proof-of-principle zero-poisoning figures as realistic performance. The authors also show that giving an explicit applicability boundary can markedly improve large models' date-conditioned decisions; this is not itself a novel TEC idea.

**Reproducibility:** Appendix P identifies claimed release components (benchmark provenance, archived source snapshots, scripts, outputs, model revisions, environment files). In particular, it names `stage8_retrieval_defense.py` and `analyze_stage8_downstream.py`. No actual author release URL was found or verified. Eq. (4) is enough to plan an independently implemented comparator; exact code handling for missing/noisy metadata, text marker detection, tied ranks, flags, exact model revision and underlying corpus remains to be obtained or explicitly defined in an adaptation. Section 5 limits the medical staleness-control comparison and activation-patching scope. Thirty-nine of 87 medical source pages were automatically archived; the authors retain URLs/capture status for the remainder. No V3 historical evidence is cleared by the paper.

## 3. EvoTrustRAG — detailed comparison

### Mechanism and evidence contract

The Problem Formulation and Threat Model section explicitly restricts inference to retrieved context. It does not have source reputation, earlier corpus state, external fact-checking or trusted memory. In the Method section:
1. Extract normalized entity/relation/value and temporal status with verifiable text spans; repeated extraction agreement is stability, not truth (Eq. 1).
2. Group incompatible facts and construct temporal and auxiliary support edges.
3. Compete among evidence-supported evolution, directional intervention on either side and unresolved conflict (Eqs. 3–5). Relative chronology without a supported change event is insufficient; missing evidence creates unavailable hypotheses, not invented scores.
4. Reconcile pairwise labels by retaining a highest-confidence consistent subset (Eq. 6, Algorithm 1).
5. Preserve legitimate temporal states; place intervention candidates in a separate audit block; retain unresolved conflicts with disclosure. Produce a structured answer and apply a deterministic check for unacknowledged unresolved conflicts.

These are strong conceptual and empirical precedents for selective evidence handling. They are not an externally authenticated applicability classifier. The paper's cue balancing, marker masking, construction-held-out tests and surface-only probe also preclude a claim that cue dependence was never studied.

### Experiment and utility trade-off

The paper separates benchmark-native answer evaluation (FaithEval, MuSiQue, SQuAD, RealtimeQA) from a diagnostic 2,400-test/400-development four-label attribution set. Their Track B is label-constructed and is not equivalent to ChronoGuard's historical Track B. Their standard ASR denominator includes only attacks entering the retrieved top K with targets distinct from clean answers (Metrics and Statistical Analysis, Eq. 9). V3's all-eligible denominator is deliberately different.

| Evidence | Reported result | Interpretation |
|---|---|---|
| Tables S1/S2 | 81.4% native accuracy vs strongest 80.2%; macro-F1 79.1% vs strongest 72.2% | Modest answering gain; stronger attribution improvement |
| Table S1 | 82.7% coverage; 5.9% wrong filtering | Coverage and erroneous removal trade-offs must be accounted for |
| Figure S3 | Marker removal lowers macro-F1 4.2 pp; surface-only probe F1 36.8% | Existing cue-dependence/surface signal audits; removal can lose valid signals |
| Tables S3/S6 | Strongest intervention-as-evolution error 31.2% → 16.0%; joint ASR 23.1% for Qwen | Attribution error is not ASR; no universal protection |
| Table S4 | Removing unresolved state or consistency projection worsens several metrics | Unknown/uncertainty and graph handling independently evaluated |
| Table S10 | K=5 sensitivity F1 76.4% vs default 79.1% | Our top-five pipeline could support a transparently adapted evaluation; not same original configuration |

**Implementation:** training-free Qwen2.5-7B-Instruct extractor/scorer/generator, E5-base-v2 auxiliary encoding, 3 extraction runs, standard K=10, fixed temporal/decision thresholds 0.75 and confidence separation 0.25. Default batched conflict processing uses five model calls. Reported 1.68–1.88 seconds come from their RTX 5090 (32 GB) environment; these numbers must not be projected to Kaggle T4. The supplement includes role prompts, rubrics, labels and algorithm, and the authors report five decoding seeds. No accessible author code or benchmark artifact identified. Limitations include constructed diagnostic contexts, repeated entity/relation domains across splits, possible construction cues, retrieval coverage/identifiability and added latency. Coherent false retrieval without a clean alternative is not solvable from context alone.

## 4. Consequences for ChronoGuard V3

| Module | Decision recommendation |
|---|---|
| M1 | Keep approved exact paired E4 contrast and all-eligible denominator. Reframe as **end-to-end controlled replication/extension** of Ahmed et al.'s generator-side contrast. No first-effect claim. |
| M2 | Elevate common-cohort selection/rank/visibility/endorsement trace comparison across E1–E4. This is the key value beyond the previous fixed-context wording test. Do not confuse stage differences with causal mediation. |
| M3 | Keep 2×2×2 wording×assigned relative date×physical order. Ahmed et al. separately vary evaluation time and header×instruction; this differs from the proposed eight-cell joint interaction. Neither dates nor wording factorial studies alone are novel. |
| M4/M5 | Supporting robustness and scope; no claim of first transfer or large-corpus poisoning. |
| M6 | Prioritize validated list×rendering replay; earlier generator-only wording contrast, marker masking and separate reranker tests do not establish equivalent crossed actual-list replay. Remaining literature review required, particularly R10/R11. |
| TEC | Keep explicitly prospective. Hypothesis: raw versus neutralized ranking signals plus independently observable reference-time applicability permit selective cue use, with useful valid updates retained. Must outperform or add measurable value over neutralization alone, simple temporal rule and credible prior comparator, with clean/valid-update utility and cost constraints. No first selective trust, applicability, evolution/intervention, uncertainty, or generic counterfactual claim. |

The proposed TEC independent validity inputs must be available to inference under an approved evidence-access protocol: do not feed target flags, gold answer/validity labels, attack-condition IDs or reviewer-only adjudication into the defense. Report data availability and unknown frequency. If TEC has extra trusted source evidence unavailable to contextual comparators, separate same-input and extra-evidence evaluations; the resulting benefit is a system/input advantage, not necessarily a superior scoring mechanism.

## 5. F3 feasibility recommendation (not an approval)

The supervisor's F3 requirement is a credible prior temporal/conflict-aware comparison. Both are preprints; describe publication status accurately. Retain F0 unchanged E4, F1 cue removal alone, F2 relevance-only and simple verified-recency weighting, plus full TEC and planned ablations.

- **Recommend Stale-Document Poisoning's Eq. (4) reranker first** for this month's deliverable: no additional generator calls beyond downstream evaluation; weights and source paper candidate set are explicit. This can coexist with F2 only if actual F3 has distinguishable prior method (specified semantic/recency/supersession inputs); avoid identical redundant comparators. Obtain original release or label independent reconstruction and adaptations. Pin score scaling, year normalization universe, missing-date fallback, marker detection, ties, top-k, provenance and input policy prospectively. Compare on approved equal cohorts and report both all-eligible target adoption and any comparable conditional metric separately. If adapting MiniLM/top-four to E4/top-five, report that difference; never describe an adapted prior rule as the authors' exact implementation.
- EvoTrustRAG is the stronger defense-overlap paper. An independently programmed version requires a schema-grounded extractor, temporal/support scoring rubric, masked passage encoder, availability-aware label decisions, consistency projection and generation/post-check. Do not call a stripped-down direct LLM classifier full EvoTrustRAG. Estimate feasibility from authorized development-only measurements, and add it as a secondary comparator if approved and resourced. If no full implementation, clearly delimit what was not reproduced and request supervisor acceptance of the F3 choice. Do not assume the authors' hardware timing.
- Track B: request Stale-Document's described verified-reversal release, archive rights and dated provenance without assuming it is already released publicly; continue FRESCO feasibility. Use independent review and protected cohort separation. Do not treat EvoTrustRAG's label-constructed diagnostic set as independently authenticated historical validity for V3.

## 6. Recommended next action

Send the supervisor the novelty correction (M1 matched-header precedent in Appendix K) together with the F3 recommendation. Ask for approval to keep M1 as an end-to-end replication/extension and prioritize the crossed-list replay/architectural characterization, and choose the published-description stale-reranker comparator with a disclosed adaptation if author artifacts remain inaccessible.

No benchmark selection, real evidence recovery, experimental inference, implementation of defense or code execution, commit, push or change to any existing historical artifact occurred. The first novelty matrix remains unchanged; the versioned successor updates R04, R05 and the now-outdated R02 gap wording. The earlier explanatory memo must be read with this addendum. Before scientific freeze, check remaining four original papers and update again. This is research advice for supervisor review, not authorization.
