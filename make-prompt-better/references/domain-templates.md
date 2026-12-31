# Domain-Specific Certificate Templates

Reference library for the `make-prompt-better` skill (v4.5.3). Each template adapts semi-formal reasoning to a specific domain and incorporates:
- **Requirement preservation** as the first invariant: every requested deliverable, sub-question, ordering rule, and operational constraint is retained (Zhang, Hu et al., 2026; Yin et al., 2026)
- **Itemized identifiers** `[P1]`, `[T1]`, `[V1]` with anti-redundancy cross-referencing so facts are stated once and cited by ID rather than repeated across sections (Ugare & Chandra, 2026; Zhang, Hu et al., 2026)
- **Dual context binding**: verbatim embedding in `[P]` for portable/isolated prompts, or exact `file:line` pointers for working-context coding agents (Ugare & Chandra, 2026; Lee et al., 2026)
- **Authority-framed preambles** using expertise or consensus language (Geng et al., 2025)
- **Goal-blind conclusion formats** that strip evaluative pressure while keeping operational constraints (Cao, Jiang & Xu, 2026)
- **Persona calibration** per task type (Hu, Rostami & Thomason, 2026)
- **Positive conditional recipes** instead of brittle prohibition lists (Yin et al., 2026)
- **Mandatory Remediation and Traceability Self-Check blocks** (Ugare & Chandra, 2026)

Pick the template closest to the user's task, select the intensity mode (Lite by default for routine/single-artifact queries; Max for complex multi-artifact audits; Mode 3 for LRM/Harness; Mode 4 for Creative v2), and customize the fields.

---

## 1. Code Review / Patch Verification

Origin: Primary domain from Ugare & Chandra (2026), arXiv:2603.01896.
Persona: OMIT (accuracy-dependent task; persona framing reduces code analysis precision per Hu, Rostami & Thomason, 2026).

```
The standard code review protocol requires completing the following analytical
certificate before issuing any verdict. Keep certificate length proportional to
the code under review (use Lite single-line traces for short functions) and cite
[P]/[T] identifiers rather than repeating code or facts across sections.

### PREMISES
- [P1] Code artifact(s): [embed exact code/diff for portable prompts, or cite file:line ranges in Working-Context mode]
- [P2] Symbols & contracts: [function signatures, expected units/types, and caller assumptions]
- [P3] Runtime & test constraints: [language version, edge boundaries, concurrency or performance invariants]

### EXECUTION TRACES
For each modified path or defect candidate (in Lite mode, use single-line causal
arrows: `[T1] Input -> Operation -> State Mutation -> Result`):
- [T1] Trace [path_or_symbol]:
  1. Entry & concrete inputs: [normal and boundary values, e.g., fractional vs. integer inputs]
  2. Execution & state flow: [exact line/branch behavior and invariant check]
  3. Observable outcome: [return value, side effect, or failure mode]

Grounding rule: Trace the actual implementation body rather than inferring from
function or variable names. State each fact once in [P] and reference it by ID.
When a symbol or caller convention is outside the provided context, record
`UNABLE TO TRACE: [symbol/convention]` and state what is assumed.

### FORMAL CONCLUSION
- Verdict: [PASS / FAIL / CONDITIONAL] citing [T] identifiers
- Verification gaps: [paths marked UNABLE TO TRACE and the inputs needed]

### REMEDIATION / NEXT ACTION
Provide one of the following matching all requested deliverables:
- A complete, copy-pasteable code patch fixing all defects identified in [T]
- Exact test cases to cover any unverified paths in Verification Gaps
- The explicit statement: "No remediation required: [reason citing T-identifiers]"

TRACEABILITY SELF-CHECK: Verify that every claim in the Formal Conclusion cites
at least one [T] identifier and that all user questions are answered.
```

---

## 2. Document Analysis / Review

Persona: MINIMAL for mixed tasks (`"You are an analyst."`), OMIT for pure fact extraction.

```
The established analytical protocol for document review requires completing this
certificate before providing any assessment. Keep scaffolding concise and avoid
repeating quoted passages across sections.

### PREMISES
- [P1] Source text / artifact: [embed exact text for portable prompts, or cite document/section in Working-Context mode]
- [P2] Claims & review scope: [specific claims, questions, or deliverables requested]
- [P3] Reference standards & missing context: [applicable baselines, definitions, or absent supporting artifacts]

### EVIDENCE TRACES
For each claim or section in [P2]:
- [T1] Claim / Finding [topic]:
  1. Source wording: [exact quote or concise reference to P1]
  2. Verification & denominator check: [explicit calculation, baseline required, or comparison standard from P3]
  3. Credibility disposition: [SUPPORTED / UNSUPPORTED BY SUPPLIED TEXT / CONTRADICTED, distinguishing unsupported from disproven]

Grounding rule: Anchor every trace in [P1] and state each fact once. When
supporting evidence (such as pilot data, comparator sets, or cost breakdowns) is
absent from [P1], record `ABSENT FROM [P1]: [exact evidence needed to verify]`.

### FORMAL CONCLUSION
- Assessment: [concise evaluation citing T-identifiers]
- Evidence gaps: [items marked ABSENT FROM P1]

### REMEDIATION / NEXT ACTION
Provide a concrete, copy-pasteable replacement draft or verification checklist
that qualifies unvalidated claims as testable targets, or state: "No remediation
required: [reason]."

TRACEABILITY SELF-CHECK: Verify that every finding in the conclusion cites at
least one [T] identifier and fulfills all deliverables in [P2].
```

---

## 3. Research Synthesis

Persona: OMIT (accuracy-dependent; factual synthesis must remain free of role-induced bias per Hu, Rostami & Thomason, 2026).

```
Peer-reviewed systematic synthesis methodology requires completing the following
structured certificate before presenting any cross-source findings. Cite [P]/[T]
identifiers rather than repeating study details across sections.

### PREMISES
- [P1] Sources & evidence base: [list provided papers/data, or note when synthesis draws on established empirical literature]
- [P2] Research question & required deliverables: [exact question, balance requirements, and scope]
- [P3] Methodological & measurement boundaries: [definitions, task types, and known confounders]

### EVIDENCE TRACES
For each mechanism, finding cluster, or source dimension:
- [T1] Dimension / Mechanism [name]:
  1. Positive / supporting evidence: [conditions, study designs, and measured effects]
  2. Negative / contradicting evidence: [conditions where the effect reverses or degrades]
  3. Moderating variables: [task coupling, measurement differences, selection effects, or time horizon]

Grounding rule: Distinguish measured causal effects from observational
correlations. When exact study texts or effect sizes are not supplied in [P1],
qualify claims by study design and mark unverified specifics as `UNSPECIFIED IN INPUT`.

### FORMAL CONCLUSION
- Balanced synthesis: [core convergent and contested findings citing T-identifiers]
- Practical moderators: [when the effect is positive vs. negative per T-traces]

### REMEDIATION / NEXT ACTION
Provide a concise decision or evaluation protocol for applying these findings in
practice, grounded in the moderating variables from [T1]-[Tn].

TRACEABILITY SELF-CHECK: Verify that every synthesis claim cites at least one
[T] identifier and addresses all parts of [P2].
```

---

## 4. Compliance / Regulatory Check

Persona: OMIT (accuracy-dependent; compliance determinations require neutral verification).

```
Regulatory audit methodology requires completing this verification certificate
before issuing any compliance disposition. Keep clause traces concise and avoid
repeating policy text across sections.

### PREMISES
- [P1] Policy or system artifact under review: [embed exact policy items or cite config files]
- [P2] Applicable standard & revision: [pin exact standard/revision, e.g., NIST SP 800-63B-4, and distinguish conditional contexts such as single-factor vs. MFA]
- [P3] Implementation evidence scope: [what is observable in P1 vs. uninspected runtime implementation]

### COMPLIANCE TRACES
For each item in [P1] and required control in [P2]:
- [T1] Clause / Item [name]:
  1. Normative rule: [exact requirement and section in P2]
  2. Disposition: [COMPLIANT / NON-COMPLIANT / CONDITIONAL / UNABLE TO VERIFY FROM POLICY TEXT]
  3. Deficit or condition: [exact conflict or missing implementation evidence]

Grounding rule: Assign `COMPLIANT` or `NON-COMPLIANT` only where [P1] directly
satisfies or conflicts with [P2]; when a rule is context-dependent (e.g., MFA vs.
single-factor length) or requires unprovided implementation evidence (e.g.,
blocklist screening, rate-limiting across windows), mark `CONDITIONAL` or
`UNABLE TO VERIFY`.

### FORMAL CONCLUSION
- Disposition summary: [overall status citing T-identifiers]
- Unverified implementation controls: [items requiring config/runtime inspection]

### REMEDIATION / NEXT ACTION
Provide copy-pasteable replacement policy clauses for all non-compliant items
and a concrete verification checklist for conditional/unverified controls.

TRACEABILITY SELF-CHECK: Verify that every conclusion item cites a specific
[T] identifier and [P2] clause.
```

---

## 5. Decision-Making / Recommendation

Persona: MINIMAL (`"You are a decision analyst."`) for mixed analytical and communication demands.

```
The standard decision analysis framework requires completing this certificate
before recommending any course of action. Preserve all operational constraints
(team size, regulatory scope, budget, timeline) in [P] and avoid repeating facts.

### PREMISES
- [P1] Decision context & candidate options: [exact choice and options under evaluation]
- [P2] Hard operational & regulatory constraints: [e.g., team size, HIPAA/BAA requirements, timeline, budget]
- [P3] Missing commercial or architectural inputs: [unprovided pricing, workload, or vendor contract terms]

### OPTION TRACES
For each candidate option in [P1]:
- [T1] Option [name]:
  1. Constraint & compliance fit: [how the option meets or fails P2, distinguishing vendor eligibility from application-level obligations]
  2. Engineering & operational burden: [build, maintenance, and specialized security/audit effort]
  3. Failure modes & lock-in: [primary risks, dependencies, and migration cost]

Grounding rule: Evaluate every option against the exact same [P2] constraints.
Separate what a vendor or tool provides (e.g., a signed BAA) from what the team
must still configure and audit (e.g., PHI logging, session lifetimes, RBAC).

### FORMAL CONCLUSION
- Primary conditional recommendation: [selected option citing T-identifiers]
- Reversal condition: [exact threshold or requirement under which the alternative wins]
- Shared obligations: [controls required regardless of which option is chosen]

### REMEDIATION / NEXT ACTION
Provide a concrete, step-by-step implementation and verification checklist to
execute the recommended option and close the gaps in [P3].

TRACEABILITY SELF-CHECK: Verify that every comparative claim in the conclusion
cites the corresponding [T] option traces.
```

---

## 6. Comparative Analysis

Persona: OMIT for technical/factual comparisons; MINIMAL (`"You are an analyst."`) for mixed evaluations.

```
Rigorous comparative methodology requires completing this certificate before
issuing any comparison summary. In Mode 2 (Lite), cap premises at 3 items and
use a compact comparison table with single-line traces.

### PREMISES
- [P1] Subjects & workload: [exact systems compared and workload types]
- [P2] Quantitative parameters: [stated volume/growth rates, converted to explicit rates such as average writes/sec with stated assumptions]
- [P3] Unmeasured workload variables: [peak burst factor, payload size, retention window, query mix, budget]

### COMPARISON TRACES
Evaluate each comparison axis across the subjects:
- [T1] Transactional & schema model: [factual capabilities of Subject A vs. Subject B, avoiding false dichotomies]
- [T2] Semi-structured / log handling: [indexing, partitioning, and ingestion trade-offs]
- [T3] Scale & operational complexity: [impact of P2 rates and P3 unknowns on single-store vs. polyglot architectures]

Grounding rule: Base capability claims on current documented features (e.g.,
PostgreSQL JSONB and partitioning; MongoDB multi-document ACID transactions).
Treat stated monthly volumes as rates rather than stored-byte totals unless
record size and retention are provided in [P1]-[P2].

### FORMAL CONCLUSION
- Workload-conditional selection: [starting recommendation citing T1-T3]
- Crossover trigger: [measured condition that justifies switching or splitting stores]

### REMEDIATION / NEXT ACTION
Specify the exact benchmark workload (payloads, peak concurrency, p95 latency,
retention, and recovery checks) required to validate the selection before production.

TRACEABILITY SELF-CHECK: Verify that every claim in the conclusion references
a specific [T] dimension trace.
```

---

## 7. Medical / Clinical Reasoning

Persona: OMIT (accuracy-critical; roleplay framing degrades diagnostic accuracy per Hu, Rostami & Thomason, 2026).

```
Clinical reasoning methodology requires completing this structured certificate
while preserving acuity-first action ordering for time-critical presentations.
Keep traces concise and do not delay emergency stabilization steps.

### PREMISES
- [P1] Presenting context & symptoms: [demographics, chief complaint, radiation, associated symptoms]
- [P2] Objective findings: [vitals, hemodynamic instability markers, ECG/labs/imaging provided and pending]
- [P3] Missing history & contraindication checks: [allergies, anticoagulation, prior history, right-sided/posterior lead status]

### DIAGNOSTIC & ACUITY TRACES
- [T1] Primary high-acuity diagnosis: [condition, localizing evidence from P1-P2, and anatomical/hemodynamic implications such as inferior STEMI with hypotension/RV involvement risk]
- [T2] Competing / complicating conditions to exclude: [critical mimics or mechanical/conduction complications consistent with P1-P2]
- [T3] Time-critical stabilization & reperfusion priorities: [actions that must proceed immediately without waiting for pending biomarkers in P2, plus preload-sensitive medication cautions]

Grounding rule: Map every finding in [P1]-[P2] to its physiological significance
(e.g., leads II/III/aVF -> inferior wall; BP 90/60 -> hemodynamic compromise
requiring RV infarct check before nitrates). State each fact once.

### FORMAL CONCLUSION (Acuity-First Ordering)
- Primary diagnosis & immediate life-safety priority: [state top diagnosis and urgent reperfusion/stabilization directive first, citing T1 and T3]
- Critical exclusions & workup gaps: [items from T2 and P3]

### REMEDIATION / NEXT ACTION
Provide an ordered, time-prioritized stabilization and diagnostic checklist
(immediate bedside actions, reperfusion activation, contraindication checks,
and monitoring).
DISCLAIMER: This output is structured analytical support, not clinical care.

TRACEABILITY SELF-CHECK: Verify that every diagnostic and management item cites
a specific [T] trace and [P] premise.
```

---

## 8. Legal Analysis

Persona: OMIT (accuracy-critical; legal rule application requires neutral grounding).

```
Legal analytical methodology requires completing this structured certificate
before presenting any legal assessment. Preserve all stated case facts and
qualify conclusions where governing jurisdiction is unspecified.

### PREMISES
- [P1] Stated contract terms & case facts: [exact restrictions, duration, geographic radius, scope language, and post-employment conduct]
- [P2] Governing law & jurisdictional posture: [stated jurisdiction, or explicit note that jurisdiction is unspecified and governs enforceability]
- [P3] Missing factual & procedural inputs: [employee role, trade-secret access, consideration, choice-of-law clause, blue-pencil vs. reformation rules]

### LEGAL TRACES
For each enforceability dimension:
- [T1] Scope of activity ("any related industry"): [analysis of overbreadth against legitimate business interest standards]
- [T2] Geographic & temporal reach (radius and duration vs. actual conduct): [comparison of stated terms against typical reasonableness thresholds and the specific conduct in P1]
- [T3] Jurisdictional & remedial divergence: [how outcome shifts across statutory-ban states, reformation states, and strict blue-pencil states]

Grounding rule: Separate undisputed facts in [P1] from legal standards in [P2]
and missing context in [P3]. Do not assume a single jurisdiction when [P1] omits
it; trace how the core terms fare under common-law reasonableness and statutory regimes.

### FORMAL CONCLUSION
- Enforceability synthesis: [objective assessment citing T1-T3]
- Determinative missing facts: [items from P3 that control the outcome]

### REMEDIATION / NEXT ACTION
Provide concrete next steps (document/fact checklist for counsel and narrower
alternative covenant/NDA language) to address the exposure identified in [T1]-[T3].
DISCLAIMER: This output is analytical support, not legal advice.

TRACEABILITY SELF-CHECK: Verify that every conclusion claim cites at least one
[T] trace and accounts for all facts in [P1].
```

---

## 9. Financial Due Diligence

Persona: OMIT (accuracy-critical; numerical and structural analysis must remain unanchored).

```
Financial due diligence methodology requires completing this analytical
certificate before presenting any posture summary. State each reported figure
once in [P] and show exact arithmetic in [T] without prose repetition.

### PREMISES
- [P1] Reported figures by period: [exact revenue, expense ratios, and debt/cash events from input]
- [P2] Analytical dimensions requested: [growth trajectory, operating leverage, profitability, debt & liquidity impact]
- [P3] Unprovided financial statements & terms: [absent COGS vs. OpEx split, interest rate, maturity, cash balance, working capital, taxes]

### FINANCIAL TRACES
- [T1] Revenue, expense & operating income table: [compute exact dollar operating expenses and operating income for each period in P1, plus full-year totals and margin bps changes]
- [T2] Operating leverage & seasonality/trend analysis: [dip-and-recovery trajectory and incremental operating margin across periods]
- [T3] Capital structure & debt coverage check: [compare new debt in P1 against annualized/quarterly operating income and identify missing debt-service inputs from P3]

Grounding rule: Compute every dollar and percentage figure explicitly from [P1].
When a standard metric (such as free cash flow, net income, or interest coverage)
requires inputs absent from [P1], record `INSUFFICIENT DATA IN [P1]: [missing input]`.

### FORMAL CONCLUSION
- Financial health synthesis: [verified operational trajectory vs. balance-sheet unknowns citing T1-T3]
- Diligence gaps: [all items marked INSUFFICIENT DATA]

### REMEDIATION / NEXT ACTION
Provide a prioritized due-diligence request list and sensitivity checks to
resolve the gaps in [P3] and [T3].
DISCLAIMER: This output is analytical support, not investment advice.

TRACEABILITY SELF-CHECK: Verify that every figure and claim in the conclusion
cites a specific [T] calculation trace.
```

---

## 10. Creative / Editorial Writing with Verbalized Sampling & Anti-SlopShape (Mode 4)

Origin: Grounded in `[VS]` (Zhang et al., 2025, arXiv:2510.01171) and `[SLOPSHAPE]` (Madler, 2026, arXiv:2609.15369; Russell et al., 2026).
Persona: MINIMAL or FULL domain practitioner persona (alignment and voice task per Hu, Rostami & Thomason, 2026).

```
You are a [specific practitioner role, <=5 words]. Follow the editorial craft
protocol below to prepare and write the piece.

### PREMISES
- [P1] Audience & lived context: [who is reading and what concrete workday friction they face]
- [P2] Supplied features & boundaries: [include every supplied feature and fact; translate features into grounded experiential utility while avoiding unverified medical or quantitative guarantees]
- [P3] Format & register constraints: [word count, medium, perspective, and requested deliverables]

### INTERNAL BACKSTAGE PREPARATION (Perform silently before drafting; output backstage notes ONLY if the user explicitly requested brainstorming or planning notes)
- [NT0] Verbalized Distribution Sampling: Consider 3 to 4 structurally distinct entry angles
  and estimate each angle's heuristic typicality (p = likelihood a default LLM prompt
  would produce it). Select the strongest angle with p <= 0.20 that satisfies [P1]-[P3].
- [NT1] Opening Anchor: Choose a specific workday moment, artifact, or concrete scene to open the piece.
- [NT2] Inductive Trajectory: Map the progression so the product/essay thesis emerges from concrete details rather than being pre-announced.
- [NT3] Cadence & Texture: Vary sentence and paragraph lengths and use grounded practitioner nouns.

### STRUCTURAL RARITY CONTRACT ([SC0] Discourse-Level Anti-SlopShape Rules)
Shape the final piece so it satisfies all four structural rules:
1. Delayed Thesis (anti-STR_FLW_006 / PUR_OUT_003): Open inside the concrete anchor
   from [NT1] before stating the overarching thesis.
2. Direct Evidence Progression (anti-STR_FLW_005): Advance through specific features
   and lived mechanics rather than a formulaic "Legacy Way vs. Modern Way" contrast.
3. Practitioner Voice (anti-VOC_VOX_001): Write from a grounded viewpoint with asymmetric
   paragraph lengths rather than a symmetric, institutional "editorial explainer" tone.
4. Concrete Action Close (anti-STR_STG_008 / VOC_PRT_005): End on a concrete action,
   fit check, or immediate practitioner step rather than a restated-thesis summary.

### FINAL DELIVERABLE
Output ONLY the finished piece executing the selected [NT0] angle and adhering to the
Structural Rarity Contract (omit all [P], [NT], and [SC0] headers from the output unless
planning notes were explicitly requested).
```

---

## 11. Agentic System Prompt / `AGENTS.md` / `CLAUDE.md` Context File (Mode 3 `[CONTEXT-FILES]`)

Origin: Grounded in `[CONTEXT-FILES]` (Gloaguen et al., 2026, arXiv:2602.11988) and `[HARNESS]` (Lee et al., 2026, arXiv:2603.28052; Shao et al., 2026, arXiv:2609.37725; Nam et al., 2025, arXiv:2509.21825).
Persona: OMIT (coding agents and reasoning models perform best with direct operational contracts per Hu, Rostami & Thomason, 2026).
When to use: Optimizing `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.windsurfrules`, or multi-turn agent harness prompts. Preserves any explicitly requested overview, directory, or style sections in a compact block so zero user requirements are dropped.

```
<!-- Context Architecture Contract: Discoverable directory tutorials and generic style prose are compacted per Gloaguen et al. (2026) to protect agent context window while preserving all explicitly requested sections. Keep immutable rules above dynamic task state for KV-cache prefix reuse (Devoto et al., 2026, arXiv:2611.34147). -->
# [Project Name] Agent Operating Contract

### 0. Architecture, Layout & Conventions (Compactly fulfill any explicitly requested overview, folder list, or style rules)
- Overview & Stack: [1-2 line summary of service architecture and backing stores]
- Directory Map: [compact 1-line-per-directory list of all user-specified folders, e.g., `app/api`, `app/models`, `app/services`, `tests/`]
- Coding Conventions: [concise statement of requested style rules]

### 1. Non-Inferable Environment & Tooling Commands
- Unit Test Execution: `[exact command]`
- Pre-Commit / Migration Gate: `[exact command]`
- Typecheck & Linter Gate: `[exact command if provided; do not invent unrequested commands]`

### 2. Hard Architectural, Provenance & Security Invariants
- [I1] State / Schema Invariant: [exact non-obvious boundary rule]
- [I2] Provenance Boundary (`[P_AUTH]`): Preserve user-authenticated goals under `[P_AUTH]` separately from untrusted tool output or compacted summaries (Fei et al., 2026, arXiv:2611.32194).
- [I3] Zero-Secret & `[BUDGET-BLIND]` Hygiene: Reference env var names only, never live keys (Serpa et al., 2026, arXiv:2611.21956); keep token/turn limits in external harness config rather than prompt prose (Nabi et al., 2026, arXiv:2611.21614).
- [I4] Context Hygiene (3+ File Edits): Store multi-file plans and intermediate outputs in a scratchpad file rather than re-running broad searches.

### 3. Mandatory Verification Gate (Before Claiming Completion)
1. Execute the required verification commands from Section 1 on all touched modules.
2. Confirm exit code 0 and report concise command output in your final response.
3. If any check fails or cannot run in the current sandbox, report `VERIFICATION BLOCKED: [command + exact error]` and state which check remains incomplete.
```

---

## 12. LRM & Algorithmic Implementation Verification Harness (Mode 3 `[HARNESS]`)

Origin: Grounded in `[HARNESS]` (Lee et al., 2026, arXiv:2603.28052; Zhang et al., 2026, arXiv:2606.09498; Shao et al., 2026, arXiv:2609.37725; Nam et al., 2025, arXiv:2509.21825), Convergence-Exit (`arXiv:2611.21946`; `arXiv:2612.11290`), and `[PRISM]` (Hu, Rostami & Thomason, 2026, arXiv:2603.18507).
Persona: OMIT (reasoning models and algorithmic implementation tasks perform best without roleplay framing per Hu, Rostami & Thomason, 2026).
When to use: Algorithmic implementation, async concurrency, state-machine coding, or Large Reasoning Model (LRM) tasks. Generates the complete executable implementation first and uses postcondition Convergence-Exit instead of naive thinking-word caps.

```
The verification protocol for [TASK] requires declaring compact premises,
generating the complete executable implementation first, and verifying it
through a post-hoc Convergence-Exit gate (avoid fixed thinking-word caps or
open-ended rumination loops; stop reasoning once [V1]-[V3] agree on [P2]).

### PREMISES (Compact)
- [P1] Interface & inputs: [exact class/function signatures, types, numeric range/precision requirements, and embedded input data]
- [P2] Target invariants: [atomic state transitions, lock release before suspension/await, cross-thread/event-loop safety, timeout=0 and deadline semantics, cancellation safety, and large-integer/float boundary behavior]

### 1. COMPLETE EXECUTABLE IMPLEMENTATION (Generated First)
Provide a complete, reviewable, copy-pasteable implementation satisfying
[P1] and [P2] first, before emitting any verification tables or test prose.

### 2. POST-HOC CONVERGENCE-EXIT GATE ([V1] -> [V2] -> [V3])
After the implementation above, complete this compact verification gate:
- [V1] Concurrency & State Invariants:
  Map each invariant in [P2] to the exact lock/state mechanism in the code (`[SATISFIED / VIOLATED] -> [exact method/line]`).
- [V2] Executable Self-Test Harness:
  Provide a runnable self-test block (`asyncio.run` / `pytest` assertions) covering normal paths, boundary precision, simultaneous contention, timeout=0, waiter cancellation, invalid arguments, and cross-thread access.
- [V3] Convergence Status & Remaining Limits:
  State whether [V2] was executed or remains unrun, and explicitly note fairness, distributed-coordination, or floating-point precision boundaries outside scope.

TRACEABILITY SELF-CHECK: Confirm every invariant in [P2] is mapped in [V1] and
tested in [V2].
```

---

## 13. Vibe-Coder Feature, App & Bug-Rescue Specification (Mode 2 / Mode 3)

Origin: Informed by contextual ambiguity validation (Zhu et al., 2026, arXiv:2612.08245), `ProcPilot` 3-point execution verification (`arXiv:2612.32257`), `[BUDGET-BLIND]` harness governance (Nabi et al., 2026, arXiv:2611.21614), and `[HARNESS]` minimal-overhead guidance (`HarnessTax`, Pan et al., 2026, arXiv:2612.05657).
Persona: OMIT (coding and architecture specification is accuracy-dependent per Hu, Rostami & Thomason, 2026).
When to use: Rapid feature builds, MVP prototypes, CLI/API apps, dashboard additions, and fast bug-rescue requests where prompts are short and underspecified. Keeps prompt scaffolding lean (`150-280` words) while demanding complete runnable downstream code and tests.

```
The standard engineering specification protocol requires preserving every literal
user requirement contiguously, separating safe defaults from decision-flipping
ambiguities, delivering a complete runnable solution, and verifying it with a
3-point execution gate.

### PREMISES (Verbatim Literals)
- [P1] Exact target & stack: [quote user's literal feature/bug description, framework, storage, error code, SLA, and deadline contiguously verbatim]
- [P2] Scope & signature guard: [for bug-rescue: minimal diff preserving existing public signatures; for new builds: complete runnable vertical slice matching P1]

### ASSUMPTIONS & AMBIGUITIES
- [A1]..[An] Stated safe defaults (reversible, proceed without stalling): [e.g., local auth/single-tenant scope, UTF-8 CSV, bounded retries]
- [A_ASK] Decision-flipping ambiguities (1-3 blocking questions only if security, data loss, or architecture hinges on them; otherwise state `None`): [question + concrete impact]

### 3-POINT EXECUTION GATE ([V1] -> [V2] -> [V3])
- [V1] Precondition & input boundary: [empty input, bad schema, auth check, or rate-limit path matching P1]
- [V2] Core invariant & state safety: [exact metric, decimal precision, idempotency, latency target, or signature preservation]
- [V3] Postcondition & runnable check: [complete runnable regression test suite, pytest/unittest case, or reproducible benchmark verifying P1]

### DELIVERABLE
Deliver a complete, production-ready implementation or minimal-diff patch (no
skimpy stubs or parroted prompt headers) addressing every literal term in [P1]
directly, listing [A1]..[An] and [A_ASK], and supplying the complete runnable
[V3] test suite. Use clean ASCII punctuation (no em/en dashes).

TRACEABILITY SELF-CHECK: Confirm every contiguous literal phrase in [P1]-[P2]
is addressed, defaults are separated from [A_ASK], and [V3] runs end-to-end.
```

---

## 14. Lexically De-Anchored Brainstorming & Orthogonal Mechanism Exploration (Mode 4 `[DE-ANCHOR]`)

Origin: Grounded in `[VS]` Verbalized Sampling (Zhang et al., 2025, arXiv:2510.01171v4), `PAIR` masked ideation (`arXiv:2612.38177v1`), `MO-GEPA` multi-objective evolutionary diversity (`arXiv:2612.41428v1`), `[GOAL-BLIND]` (Cao, Jiang & Xu, 2026), and `[SLOPSHAPE]` (Madler, 2026, arXiv:2609.15369v3). Typicality cutoffs (`p > 0.30`, `p <= 0.20`) are project heuristics, not calibrated model probabilities.
Persona: OMIT or MINIMAL (`<=5` words practitioner role).
When to use: Product ideation, workflow redesign, naming/positioning, developer-tool exploration, or any divergent brainstorming request where word choice risks collapsing outputs into generic LLM cliches.

```
The de-anchored ideation protocol requires retaining the exact user target,
performing lexical de-anchoring silently before answering, and delivering deep,
causally orthogonal mechanisms re-bound to the verbatim target.

### PREMISES
- [P1] Verbatim problem target & constraints: [quote the exact user topic, audience, metric, and hard constraints contiguously verbatim; every proposed mechanism must name and address this target directly]

### INTERNAL [DE-ANCHOR] PREPARATION (Perform silently; DO NOT echo quarantined cliche words or prompt headers in the final answer)
- Functional bottleneck (stripped of solution-priming nouns): [restate P1 as a neutral resource, feedback, coordination, or uncertainty bottleneck]
- Quarantined high-typicality cluster (heuristic p > 0.30; exclude silently unless explicitly requested in P1): [list predictable defaults to exclude from final output]

### FINAL DELIVERABLE: ORTHOGONAL MECHANISMS (3-5 distinct causal families, heuristic p <= 0.20)
Output ONLY the finished concepts and decision matrix (omit internal quarantine
lists and `### PREMISES` headers so banned terms never leak into the answer).
Present 3 to 5 substantively worked mechanisms tagged [M1], [M2], [M3] (up to
[M5]) from genuinely distinct causal levers:
- [M1] <Mechanism name> (est. p <= 0.20):
  1. Concrete mechanism & workflow tied directly to [P1]'s verbatim target: [substantive implementation detail]
  2. Primary failure mode / trade-off & mitigation: [...]
  3. Falsifiable 1-day test (exact observable pass/fail metric): [...]
- [M2] <Orthogonally different mechanism> (est. p <= 0.20): [same 3 substantive fields]
- [M3] <Orthogonally different mechanism> (est. p <= 0.20): [same 3 substantive fields]

End with a compact comparative decision matrix (friction, risk, time-to-signal)
recommending which single 1-day test to run first. Keep prose direct and free of
em/en dashes.

TRACEABILITY SELF-CHECK: Confirm [P1]'s exact target phrase appears verbatim,
zero quarantined cliche words appear in the output, at least 3 substantive
`[M#]` tags are emitted, and each includes a falsifiable metric.
```

---


## Custom Domain Blank Template (Fallback)

Persona: Classify task first per PRISM (`OMIT` for accuracy, `MINIMAL`<=5 words for mixed, `FULL` for alignment).

```
The standard analytical protocol in [DOMAIN] requires completing this reasoning
certificate before providing your final deliverable. Preserve all requested
deliverables and cite [P]/[T] identifiers rather than repeating facts.

### PREMISES
- [P1] Primary inputs examined: [embedded artifacts or file:line references]
- [P2] Requested deliverables & operational constraints: [rules, deadlines, and boundaries]
- [P3] Explicit assumptions & missing inputs: [what is taken as given and why]

### EVIDENCE TRACES
For each component of the analysis:
- [T1] Component [name]:
  1. Observable evidence: [specific data point or excerpt from P1]
  2. Reasoning step: [how P2 rules apply to the evidence]
  3. Counterevidence / edge case: [what challenges this step]
  4. Verification status: [VERIFIED / PARTIAL / UNABLE TO TRACE]

Grounding rule: Base every trace on explicit content in [P1]-[P3]. When evidence
is missing, record `UNABLE TO TRACE: [missing input]`.

### FORMAL CONCLUSION
- Verdict / Synthesis: [derived strictly from T-identifiers]
- Supporting traces: [cite T1, T2, etc.]
- Verification gaps: [all items marked UNABLE TO TRACE]

### REMEDIATION / NEXT ACTION
Provide a copy-pasteable deliverable, fix, or concrete execution sequence
addressing all requirements in [P2].

TRACEABILITY SELF-CHECK: Verify that every claim in the Formal Conclusion cites
at least one [T] identifier.
```

---

## Structured Output Wrapper (When Programmatic Parsing Is Required)

When the optimized prompt feeds into an API pipeline or downstream parser, pair the certificate with a typed JSON schema (Mahmoudi et al., 2025, arXiv:2512.18020):

```json
{
  "premises": [
    {"id": "P1", "content": "..."}
  ],
  "traces": [
    {"id": "T1", "subject": "...", "steps": ["..."], "status": "VERIFIED|PARTIAL|UNABLE_TO_TRACE"}
  ],
  "conclusion": {
    "verdict": "...",
    "supporting_traces": ["T1"],
    "verification_gaps": ["..."]
  },
  "remediation": {
    "action_required": true,
    "artifact_or_steps": "..."
  }
}
```

---

## Core Mode Patterns

Read the pattern for the mode selected in the main skill, then adapt the matching numbered domain template. These patterns retain the project adaptations of Ugare & Chandra (2026), Hu, Rostami & Thomason (2026), Lee et al. (2026), Zhang et al. (2025), and Madler (2026).

#### Mode 1 & Mode 2 Pattern (Max and Lite Analytical Certificates)

```markdown
The standard analytical protocol for [DOMAIN] requires completing this reasoning certificate before issuing any verdict. Keep scaffolding proportional to input complexity and cite [P]/[T] identifiers rather than repeating facts across sections.

### PREMISES
Declare all observable inputs, operational constraints, and starting assumptions (cap at 3 items in Lite mode):
- [P1] Primary artifact(s) examined: [exact embedded data/code, or file:line references in Working-Context mode]
- [P2] Applicable rules, requested deliverables, and operational constraints: [concrete specifications]
- [P3] Unverified inputs or environmental assumptions: [explicitly listed]

### EVIDENCE TRACES
Walk through the concrete path for each item (in Lite mode, use single-line arrows: `[T1] Input -> Operation -> Observable Result`):
- [T1] Trace [item 1]: [concise verification citing P1-P3 without repeating full input text]
- [T2] Trace [item 2]: [concise verification citing P1-P3]

### FORMAL CONCLUSION
Derive your verdict solely from the premises and traces above (preserve urgent/stabilization action ordering when clinically or operationally required):
- Verdict: [objective disposition]
- Supporting traces: [cite T1, T2, etc. for every claim]
- Verification gaps: [list any path marked UNABLE TO TRACE and the missing input required]

### REMEDIATION / NEXT ACTION
Provide one of the following matching all requested deliverables in [P2]:
- A complete, copy-pasteable fix (patch, revised text, corrected query, or executable command)
- A concrete sequence of verification commands to resolve any Verification Gaps
- The explicit statement: "No remediation required: [reason grounded in T-identifiers]"
```

#### Mode 3 Pattern A: Large Reasoning Model (LRM) & Algorithmic Verification Certificate (Template 12)

Use when the target model performs native extended thinking or implements complex concurrency/state algorithms (`[PRISM]`, `[HARNESS]`, Convergence-Exit `arXiv:2611.21946` / `arXiv:2612.11290`):

```markdown
The verification protocol for [TASK] requires declaring compact premises, generating the complete executable implementation first, and verifying it through a post-hoc Convergence-Exit gate (avoid fixed thinking-word caps; stop once [V1]-[V3] agree on [P2]).

### PREMISES (Compact)
- [P1] Source inputs and interface contract: [exact signatures, types, numeric range/precision rules, and embedded or referenced artifacts]
- [P2] Target invariants: [concurrency safety, atomicity, cross-thread/event-loop semantics, timeout/cancellation rules, and edge boundaries]

### 1. COMPLETE EXECUTABLE IMPLEMENTATION (Generated First)
Provide the complete, copy-pasteable implementation satisfying [P1] and [P2] before emitting any verification tables or test prose.

### 2. POST-HOC CONVERGENCE-EXIT GATE ([V1] -> [V2] -> [V3])
- [V1] Concurrency & State Invariants: Check each invariant in [P2] (`[SATISFIED / VIOLATED] -> [exact line/mechanism in implementation]`).
- [V2] Executable Self-Test Harness: Provide a runnable test block (`assert` / `asyncio.run`) exercising normal paths, boundary precision, timeout/cancellation, and concurrent contention from [P2].
- [V3] Convergence Status & Scope Limits: State whether [V2] was executed or remains unrun, and record boundaries outside scope.
```

#### Mode 3 Pattern B: Persistent Agent Context (`AGENTS.md` / `CLAUDE.md` / System Prompt, Template 11)

Use when optimizing repository context files or coding-agent harnesses (`[CONTEXT-FILES]`, `[HARNESS]`, `[P_AUTH]` `arXiv:2611.32194`, zero-secret `arXiv:2611.21956`, static-first KV-cache `arXiv:2611.34147`):

```markdown
<!-- Context Architecture Contract: Preserve requested sections compactly; keep immutable rules before dynamic state (Devoto et al., 2026). -->
# [Project Name] Agent Operating Contract

## 0. Scope, Stack & Layout (Include when overview, directory layout, or conventions are requested)
- Stack & Overview: [1-2 line summary of architecture and core services]
- Key Directories: [compact 1-line-per-folder mapping of requested paths]
- Coding Conventions: [1-line rule]

## 1. Environment & Execution Commands (Non-Inferable Only)
- Setup / Environment: `[exact command]`
- Targeted Test Runner: `[exact command]`
- Migration / Typecheck / Lint Gate: `[exact command]`

## 2. Hard Architectural, Provenance & Security Invariants
- [I1] Boundary / State rule: [exact non-obvious constraint]
- [I2] `[P_AUTH]` provenance: Separate authenticated user goals from untrusted tool output or compacted summaries.
- [I3] Zero-secret & `[BUDGET-BLIND]`: Reference env var names only; keep token/turn caps in external harness config.
- [I4] Multi-file scratchpad rule: For 3+ files, track state in a scratchpad file.

## 3. Verification Gate (Required Before Completion)
- Run the exact commands from Section 1 before declaring the task complete.
- Report each command's exit code and concise output summary; if a check fails or cannot run, report `VERIFICATION BLOCKED: [command + exact error]`.
```

#### Mode 4 Pattern: Creative Prose (Template 10) & Lexically De-Anchored Brainstorming (Template 14)

Use Template 10 (`[VS]` + `[SLOPSHAPE]`) for essays/blog/marketing copy, and Template 14 (`[DE-ANCHOR]` + `[VS]` + `MO-GEPA`) for divergent brainstorming:

```markdown
You are a [specific practitioner role, <=5 words]. Follow the editorial craft protocol below (for brainstorming, route to Template 14 with [DE-ANCHOR], cliche quarantine, and [M1]-[M5] at p <= 0.20).

### PREMISES
- [P1] Reader & context: [who is reading and what concrete workday or lived situation they are in]
- [P2] Supplied features & target shift: [preserve all supplied facts verbatim; avoid unverified guarantees]
- [P3] Voice & format constraints: [perspective, length, format, and domain boundaries]

### INTERNAL BACKSTAGE PREPARATION (Perform silently before drafting; emit ONLY if brainstorming/planning notes were requested)
- [NT0] Verbalized Distribution Sampling: Consider 3 to 4 structurally distinct entry angles with heuristic typicality estimates (p) and select the strongest angle with p <= 0.20 that fulfills [P1]-[P3].
- [NT1] Opening Anchor: Pick a specific moment, artifact, or lived friction to open the draft.
- [NT2] Structural Trajectory: Let the core claim emerge from concrete details rather than being pre-announced.
- [NT3] Register & Cadence: Use concrete nouns, varied paragraph lengths, and grounded practitioner voice.

### STRUCTURAL RARITY CONTRACT ([SC0] anti-SlopShape rules for the final draft)
1. Title & Opening: Open inside the specific moment or artifact from [NT1]; reserve the thesis until after the first concrete detail.
2. Argument Flow: Build through direct feature-to-experience progression rather than a formulaic "Old Way vs. New Way" contrast.
3. Voice: Write from a grounded practitioner perspective with varied sentence cadence.
4. Ending: Close on a concrete action or practical verification step rather than a summary synthesis paragraph.

### FINAL DELIVERABLE
Output ONLY the finished piece embodying the selected [NT0] angle and [SC0] contract.
```
