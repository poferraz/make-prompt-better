# Research Principles Index

Quick reference for research findings, verified primary-text corrections, late-2026 updates, and project adaptations. Cited studies concern specific tasks and models; their results do not automatically validate this skill's exact thresholds or host behavior. Always review primary sources alongside the user's requirements.

---

## [META] Semi-Formal Reasoning (Ugare & Chandra, 2026)
arXiv: 2603.01896

**Finding:** Structured reasoning certificates improve traceability on selected code-analysis tasks. Earlier project benchmarks showed mixed gains and regressions across protocols; neither establishes universal superiority across all prompts or models.

**Project adaptation:** Size the evidence structure proportionally (short-return for trivial requests, `80-180` words for single-artifact asks, full certificates for multi-artifact audits). Preserve literal requested presentation order and domain wording.

**When to cite:** Explaining why analytical prompts use structured premises, traces, and conclusions rather than ad-hoc prose.

---

## [GOAL-BLIND] Purpose-Conditioned Cognition & `[BUDGET-BLIND]` (Cao, Jiang & Xu, 2026; Zhu et al., 2026; Nabi et al., 2026)
arXiv: 2602.09504, arXiv: 2612.08245v1 (BehaviorBench / Ambiguity Validation), arXiv: 2611.21614v1 (Budget-Aware Tool-Use)

**Finding:** Cao, Jiang & Xu (2026) study purpose-conditioned bias in financial prediction. Zhu et al. (2026) show 4-system discordance on underspecified engineering prompts where unstated assumptions silently flip decisions. Nabi et al. (2026) run a 5,835-run placebo RCT finding that disclosing token/turn caps inside prompts degrades program-repair accuracy by `-2.8` to `-4.2 pp`.

**Constraint:** Strip presupposed verdicts and self-counted token/turn anxiety (`[BUDGET-BLIND]`) while preserving requested deliverables, deadlines, SLAs, financial/project budgets, and literal constraints inside `[P]`. On underspecified vibe-coder prompts (Template 13), separate explicit `[A1]..[An]` safe reversible defaults from 1-3 `[A_ASK]` decision-flipping ambiguities (project adaptation of Zhu et al., 2026).

**When to cite:** Explaining why leading verdicts or token countdowns were removed while real deadlines, financial budgets, and explicit default assumptions remain.

---

## [ACE] Agentic Context Engineering (Zhang, Hu et al., 2026)
arXiv: 2510.04618 (ICLR 2026)

**Finding:** The authors study context adaptation and identify brevity bias and context collapse in iterative updates. Numbered IDs and verbatim preservation checks here are project adaptations.

**Constraint:** Assign numbered identifiers (`[P1]`, `[T1]`, `[A1]`, `[M1]`, `[V1]`) so facts appear once verbatim and are cross-referenced by ID. Quote exact user domain nouns, error codes, metrics, and standards verbatim in `[P1]`/`[P2]`. Prefer delta edits over full rewrites.

**When to cite:** Explaining itemized identifiers, verbatim literal retention, and delta-edit updates.

---

## [HIERARCHY] Instruction Hierarchy Failure (Geng et al., 2025)
arXiv: 2502.15851v4 (AAAI 2026)

**Finding:** Verified v4 results report GPT4o-mini average compliance of `45.8%` under standard system/user separation, with social consensus framing lifting Priority Adherence Rate (PAR) from `47.5%` to `77.8%` on GPT4o-mini and `14.4%` to `65.8%` on Qwen-7B. Models also carry default biases toward lowercase formatting, longer outputs, and keyword avoidance.

**Constraint:** Use protocol/consensus framing ("The standard analytical protocol requires...") and anchor verification checks near the end of the prompt to leverage recency placement.

**When to cite:** Explaining protocol-framed preambles and end-anchored verification contracts.

---

## [CODE-SMELLS] LLM Code Smells (Mahmoudi et al., 2025)
arXiv: 2512.18020

**Finding:** Audits of 200 open-source LLM systems report integration smells led by missing structured outputs (`40.5%`), unbounded max tokens (`38%`), unpinned model versions (`36%`), unset temperature (`36.5%`), and missing system messages (`34.5%`).

**Constraint:** When output is parsed programmatically, pair instructions with an explicit JSON schema or literal raw-JSON/exact-match format contract without wrapping markdown fences.

**When to cite:** Explaining typed schema wrappers or literal unwrapped output rules.

---

## [PRISM] Persona Effects (Hu, Rostami & Thomason, 2026)
arXiv: 2603.18507v1

**Finding:** Expert personas aid alignment-dependent tasks (MT-Bench Extraction `+0.65`) but degrade accuracy-dependent tasks: MMLU drops from `71.6%` baseline to `68.0%` with a minimal persona and `66.3%` with a long persona (`-5.3pp` specifically on long personas; MT-Bench Coding `-0.65`).

**Constraint:**
- Accuracy, coding, vibe-coder specs, and LRMs: omit persona.
- Mixed tasks: minimal persona (`<=5` words).
- Alignment/style tasks: full persona.

**When to cite:** Explaining why roleplay personas were omitted, capped at 5 words, or retained.

---

## [VS] Verbalized Sampling & `[DE-ANCHOR]` Lexical De-Anchoring (Zhang et al., 2025; PAIR, 2026; MO-GEPA, 2026)
arXiv: 2510.01171v4, arXiv: 2612.38177v1 (PAIR), arXiv: 2612.41428v1 (MO-GEPA)

**Finding:** Zhang et al. (2025) report `1.6-2.1x` creative diversity gains from Verbalized Sampling on open-ended tasks. `PAIR` (2026) shows masked ideation stripping solution-priming nouns beats single-prompt and Best-of-4 ideation. `MO-GEPA` (2026) explores multi-objective evolutionary diversity across distinct trade-off fronts.

**Constraint:** Standardize the project heuristic tail cutoff to `p <= 0.20` (unifying prior `p < 0.25` variance). For divergent brainstorming (Template 14), retain `[P1]`'s exact literal target phrase, abstract away priming nouns in `[DE-ANCHOR]`, quarantine the predictable `p > 0.30` cliche cluster, and emit `3-5` causally orthogonal mechanisms (`[M1]..[M5]`) re-bound directly to `[P1]` with falsifiable 1-day tests. Probability cutoffs are project heuristics, not calibrated probabilities.

**When to cite:** Explaining `[NT0]` sampling, `[DE-ANCHOR]` abstraction, cliche quarantine, and orthogonal `[M1]..[M5]` brainstorming.

---

## [SLOPSHAPE] Structural Signatures of AI Writing (Madler, 2026; Russell et al., 2026)
arXiv: 2609.15369v3 (SlopShape), arXiv: 2604.03136v6 (StoryScope)

**Finding:** Verified v3 abstract of `SlopShape` (Madler, 2026, excluding format-sensitive artifacts) evaluates 176 structural features across `2,250` human and `11,250` AI mirror texts, achieving `97.0` macro-F1 (`96.1` after self-rewording) and `68.6%` model attribution versus `16.7%` chance. `StoryScope` (Russell et al., 2026) reports `93.2%` macro-F1 across `61,608` stories. Legacy v1/v2 `98.0/98.1` and ancillary unverified feature-code figures are superseded.

**Constraint:** For editorial/creative prose (Template 10), open with a concrete observation or artifact, develop the thesis inductively, write in a direct practitioner voice, and close on a concrete action rather than a summary synthesis paragraph.

**When to cite:** Explaining discourse-level structural guidance for prose prompts.

---

## [CONTEXT-FILES] Repository Context, KV-Cache & Security Provenance (Gloaguen et al., 2026; Devoto et al., 2026; Fei et al., 2026; Serpa et al., 2026)
arXiv: 2602.11988v3, arXiv: 2611.34147v1, arXiv: 2611.32194v1, arXiv: 2611.21956v1

**Finding:** Gloaguen et al. (2026) find generated context files add cost without statistically significant average accuracy gains on tested benchmarks. Devoto et al. (2026) show static-first KV-cache suffix reuse trims prefill compute (`-15%`). Fei et al. (2026) document `91%` forged summary admission across context compaction versus `0%` for authenticated user text. Serpa et al. (2026) report secret leakage across `296/363` evaluated models (`170` under non-English pivots).

**Project adaptation:** Keep context files concise with non-inferable commands and invariants (preserving explicitly requested overview/layout sections), place immutable rules before dynamic state, tag authenticated goals `[P_AUTH]` separately from untrusted data/summaries, and reference env var names instead of live credentials. Text tags complement, never replace, runtime enforcement.

**When to cite:** Explaining `AGENTS.md`/`CLAUDE.md` compaction, static-first ordering, `[P_AUTH]` provenance, or zero-secret rules.

---

## [HARNESS] Harness Tax, Convergence-Exit & 3-Point Verification (Lee et al., 2026; Zhang et al., 2026; Shao et al., 2026; Nam et al., 2025; Pan et al., 2026; Zhou et al., 2026; Yee Zhing et al., 2026; ARBOR, 2026; ProcPilot, 2026)
arXiv: 2603.28052, arXiv: 2606.09498, arXiv: 2609.37725, arXiv: 2509.21825, arXiv: 2612.05657v1 (`HarnessTax`), arXiv: 2611.21946v1, arXiv: 2612.11290v1, arXiv: 2610.22717v1 (`ARBOR`), arXiv: 2612.32257v1 (`ProcPilot`)

**Finding:** `Meta-Harness` and `Self-Harness` show harness design shapes accuracy and cost alongside model choice; `CLM` reports `+11.4%` accuracy at `-21.5%` FLOPs on BrowseComp-Plus. `HarnessTax` (Pan et al., 2026) measures `Claude Code` costing `2.1x` `Pi` at equal pass rate and Codex subagents lifting cost `3.0x` on TB2 without lifting pass rate. Zhou et al. (2026) show fixed truncation shifts LRM accuracy by `-0.9` to `-45.5` points and declining curves are survivor-selection artifacts; Yee Zhing et al. (2026) and `ARBOR` (USC INK Lab, 2026) motivate convergence/dead-branch diagnostics (note: activation steering methods like `RIFT` are not prompting techniques; full author lists beyond first author for `2612.11290v1` and `2610.22717v1` remain outside direct browse access). `ProcPilot` (2026) reports `+5.73%` to `+17.39%` from structured 3-point runtime checks.

**Constraint:** Minimize prompt/harness ceremony (`80-180` words for short single-artifact asks), use code-first `[V1]-[V3]` Convergence-Exit gates on LRMs without naive thinking-word caps, and apply 3-point Precondition/Invariant/Postcondition checks on vibe-coder tasks (Template 13).

**When to cite:** Explaining proportional brevity, minimal harnesses, LRM Convergence-Exit, or 3-point engineering checks.

---

## [SKILLS-SDO] Skill Residency, Routing, Composition & Qualification (Yin et al., 2026; Skill++, 2026; Composition, 2026; Acumen, 2026)
arXiv: 2608.12610v1 (`@skills`), arXiv: 2611.00544v1 (`Skill++`), arXiv: 2611.34398v1, arXiv: 2612.27552v1 (`Acumen`)

**Finding:** Yin et al. (2026) analyze `56,804` public skills competing for `<100` trigger slots; no negative-vs-positive wording experiment appears in that paper. `Skill++` (2026) lifts FC@5 routing from `36.4%` to `76.3%` via clearer trigger/boundary descriptions. `arXiv:2611.34398v1` studies soft-prompt block composition (`<=7.6%` single-call vs `88.2%-100%` two-call intermediate output). `Acumen` (2026) formalizes 3-split guarded skill evaluation with control calibration and path isolation.

**Project adaptation:** Keep frontmatter `description` compact, zero-colon, and boundary-qualified ("rather than directly executing the downstream task"). Express rules as positive observable-predicate recipes strictly as a project heuristic (not an established Yin et al. experiment). Stage incompatible chained skills as Stage 1 -> Stage 2 intermediate handoffs (heuristic adaptation from soft-prompt findings, not a direct Markdown benchmark).

**When to cite:** Explaining frontmatter routing, positive recipe style, staged multi-skill handoffs, or 3-split `acumen` skill evaluation.

---

## Research Foundation (11 Principle Groups)

These studies motivate the workflow; specific templates, `p <= 0.20` cutoffs, and `[A1..An]`/`[P_AUTH]` tags are project adaptations unless noted as direct measurements.

1. **[META] Semi-Formal Reasoning** (Ugare & Chandra, 2026, arXiv:2603.01896): Proportional evidence certificates and literal ordering preservation.
2. **[GOAL-BLIND] Purpose-Conditioned Cognition & `[BUDGET-BLIND]`** (Cao, Jiang & Xu, 2026, arXiv:2602.09504; Zhu et al., 2026, arXiv:2612.08245v1; Nabi et al., 2026, arXiv:2611.21614v1): Strip leading verdicts and token-cap anxiety; retain real constraints and `[A1..An]` defaults vs `[A_ASK]`.
3. **[ACE] Agentic Context Engineering** (Zhang, Hu et al., 2026, arXiv:2510.04618): Itemized IDs, verbatim literal retention, and delta edits.
4. **[HIERARCHY] Instruction Hierarchy Failure** (Geng et al., 2025, arXiv:2502.15851v4): Protocol/consensus framing and recency verification placement.
5. **[CODE-SMELLS] LLM Integration Smells** (Mahmoudi et al., 2025, arXiv:2512.18020): Typed schemas and unwrapped literal JSON output rules.
6. **[PRISM] Persona Calibration** (Hu, Rostami & Thomason, 2026, arXiv:2603.18507v1): Omit persona on accuracy/coding/LRM tasks (`-5.3pp` long-persona MMLU drop).
7. **[VS] Verbalized Sampling & `[DE-ANCHOR]`** (Zhang et al., 2025, arXiv:2510.01171v4; `PAIR`, arXiv:2612.38177v1; `MO-GEPA`, arXiv:2612.41428v1): Noun-stripped abstraction, `p > 0.30` cliche quarantine, and `p <= 0.20` orthogonal mechanisms.
8. **[SLOPSHAPE] Structural Signatures of AI Writing** (Madler, 2026, arXiv:2609.15369v3; Russell et al., 2026, arXiv:2604.03136v6): Verified v3 `97.0/96.1` macro-F1 structural guidance and StoryScope `93.2%`.
9. **[CONTEXT-FILES] Context, KV-Cache & Security Provenance** (Gloaguen et al., 2026, arXiv:2602.11988v3; Devoto et al., 2026, arXiv:2611.34147v1; Fei et al., 2026, arXiv:2611.32194v1; Serpa et al., 2026, arXiv:2611.21956v1): Concise static-first contracts, `[P_AUTH]` provenance, and zero-secret hygiene.
10. **[HARNESS] Harness Tax, Convergence-Exit & 3-Point Gates** (Lee et al., 2026, arXiv:2603.28052; Zhang et al., 2026, arXiv:2606.09498; Shao et al., 2026, arXiv:2609.37725; Nam et al., 2025, arXiv:2509.21825; Pan et al., 2026, arXiv:2612.05657v1; Zhou et al., 2026, arXiv:2611.21946v1; Yee Zhing et al., 2026, arXiv:2612.11290v1; `ARBOR`, arXiv:2610.22717v1; `ProcPilot`, arXiv:2612.32257v1): Minimal overhead, no thinking-word caps, and 3-point execution checks.
11. **[SKILLS-SDO] Skill Residency, Routing, Composition & Qualification** (Yin et al., 2026, arXiv:2608.12610v1; `Skill++`, arXiv:2611.00544v1; Composition, arXiv:2611.34398v1; `Acumen`, arXiv:2612.27552v1): Zero-colon boundary metadata, heuristic positive recipes, staged handoffs, and 3-split guarded eval.
