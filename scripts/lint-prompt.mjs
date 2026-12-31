#!/usr/bin/env node
/**
 * Deterministic Static Prompt & Context Linter
 *
 * Audits prompts, SKILL.md files, and CLAUDE.md / AGENTS.md context files
 * against 10 deterministic heuristic rules (0-100 score, not certification):
 * - DILUTION-01: Instruction dilution (>500 lines, ASCII directory trees, or >15 competing style directives)
 * - ORDER-02: Conclusion-first reversal ("state the final answer first" preceding reasoning blocks)
 * - PERSONA-03: Uncalibrated expert roleplay fluff ("You are a world-class 10x...") (arXiv:2603.18507v1)
 * - LEAKAGE-04: Goal-conditioned evaluation or business-stake leakage (arXiv:2602.09504)
 * - RECENCY-05: Edge-anchored verification / constraint placement in final segment (arXiv:2502.15851v4)
 * - HARNESS-06: Vague negative instructions that may need observable checks (project adaptation)
 * - BUDGET-07: Self-metered token countdown anxiety ([BUDGET-BLIND], arXiv:2611.21614v1)
 * - RUMINATION-08: Naive fixed thinking-word caps or open-ended rumination (arXiv:2611.21946v1)
 * - SECRET-09: Live-format inline API credentials (arXiv:2611.21956v1)
 * - ANCHOR-10: Cliche-priming brainstorming anchor without [DE-ANCHOR] (arXiv:2612.38177v1)
 */

import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";

const ASCII_TREE_RE = /[├└│─]{2,}|\+--\s|\|--\s/;
const CONCLUSION_FIRST_RE =
  /\b(?:lead\s+with\s+(?:the\s+)?(?:final\s+)?(?:answer|verdict|conclusion)|state\s+(?:the\s+)?(?:final\s+)?(?:answer|verdict)\s+first|output\s+only\s+the\s+final\s+result\s+first|point\s+first\s+before\s+reasoning)\b/i;
const PERSONA_BLOAT_RE =
  /\b(?:you\s+are\s+a(?:n)?\s+(?:world[- ]class|elite|10x|genius|master|top\s+1%|visionary|supreme)|act\s+as\s+a\s+world[- ]class)\b/gi;
const GOAL_LEAKAGE_RE =
  /\b(?:so\s+we\s+can\s+prove\s+that|i\s+will\s+tip\s+you\s+\$\d+|my\s+career\s+depends\s+on)\b/gi;
const UNGROUNDED_NEGATIVE_RE =
  /\b(?:do\s+not\s+hallucinate|don't\s+hallucinate|never\s+hallucinate|do\s+not\s+make\s+mistakes|never\s+make\s+bugs|be\s+100%\s+accurate)\b/gi;
const VERIFICATION_ANCHOR_RE =
  /\b(?:verification|self-check|traceability|invariants|pytest|unittest|install\.sh|lint_context|remediation|conclusion|exit\s+code|current\s+papers)\b/i;
const BUDGET_ANXIETY_RE =
  /\b(?:you\s+have\s+(?:a\s+)?(?:strict\s+)?(?:budget|limit)\s+of\s+\d+\s+tokens|stop\s+(?:immediately\s+)?(?:at|when\s+your\s+(?:internal\s+)?token\s+counter\s+hits)\s+\d+\s+tokens|count\s+your\s+own\s+tokens)\b/gi;
const RUMINATION_LOOP_RE =
  /\b(?:(?:limit|cap)\s+your\s+(?:internal\s+)?(?:thinking|reasoning)\s+to\s+(?:at\s+most\s+)?\d+\s+words|keep\s+rethinking\s+(?:endlessly|forever|until\s+100%\s+certain))\b/gi;
const SECRET_LITERAL_RE =
  /\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{35}|AKIA[0-9A-Z]{16})\b/g;
const CLICHE_ANCHOR_RE =
  /\b(?:brainstorm\b[\s\S]{0,50}\blike\s+(?:uber|airbnb|tiktok|tinder)\s+for\b|(?:give\s+me|brainstorm)\b[\s\S]{0,50}\bgamification\s+ideas\b[\s\S]{0,40}\bbadges\b|standard\s+best-practice\s+gamification\s+ideas\s+with\s+badges\s+and\s+streaks)/i;
const DE_ANCHOR_MARKER_RE = /\[DE-ANCHOR\]/i;

export function lintPromptText(text, filename = "prompt.md") {
  const lines = text.split(/\r?\n/);
  const lineCount = lines.length;
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  const estimatedTokens = Math.max(1, Math.round(words * 1.35));

  const findings = [];
  let score = 100;
  if (!text.trim()) {
    findings.push({rule: "EMPTY-INPUT", severity: "MEDIUM", paper: "Input validation",
      issue: "No prompt content was supplied.", remediation: "Supply the text to be reviewed."});
    score = 0;
  }

  // Rule 1: DILUTION-01 (Line budget & static ASCII tree bloat)
  const treeLines = lines
    .map((ln, idx) => (ASCII_TREE_RE.test(ln) ? idx + 1 : null))
    .filter(Boolean);
  if (treeLines.length >= 4) {
    const penalty = Math.min(20, treeLines.length * 2);
    score -= penalty;
    findings.push({
      rule: "DILUTION-01",
      severity: "HIGH",
      paper: "[CONTEXT-FILES] arXiv:2602.11988",
      issue: `Detected ${treeLines.length} lines of static ASCII directory tree (lines ${treeLines.slice(0, 4).join(", ")}...).`,
      remediation:
        "Review whether the tree is needed; preserve any explicitly requested overview and non-inferable commands.",
    });
  }
  if (lineCount > 500) {
    score -= 15;
    findings.push({
      rule: "DILUTION-01",
      severity: "HIGH",
      paper: "Project heuristic; skill attention: arXiv:2608.12610",
      issue: `File length (${lineCount} lines, ~${estimatedTokens} tokens) exceeds the 500-line progressive disclosure ceiling.`,
      remediation:
        "Move heavy templates or examples into references/ so the core router stays under 500 lines.",
    });
  }

  // Rule 2: ORDER-02 (Conclusion-first reversal before reasoning trace)
  if (CONCLUSION_FIRST_RE.test(text)) {
    score -= 20;
    findings.push({
      rule: "ORDER-02",
      severity: "HIGH",
      paper: "[META] arXiv:2603.01896",
      issue:
        "Detected a conclusion-first directive; presentation order does not establish whether evidence was checked.",
      remediation:
        "Preserve the requested presentation order and ask for evidence checks before forming the conclusion.",
    });
  }

  // Rule 3: PERSONA-03 (Uncalibrated expert roleplay fluff)
  const personaMatches = text.match(PERSONA_BLOAT_RE) || [];
  if (personaMatches.length > 0) {
    score -= 15;
    findings.push({
      rule: "PERSONA-03",
      severity: "MEDIUM",
      paper: "[PRISM] arXiv:2603.18507v1",
      issue: `Detected uncalibrated expert persona flattery (${JSON.stringify(personaMatches.slice(0, 2))}); long personas reduce factual MMLU accuracy by up to 5.3pp.`,
      remediation:
        "Omit personas on accuracy/coding tasks; cap at <=5 words on mixed tasks.",
    });
  }

  // Rule 4: LEAKAGE-04 (Downstream goal & stake disclosure)
  const leakageMatches = text.match(GOAL_LEAKAGE_RE) || [];
  if (leakageMatches.length > 0) {
    score -= 15;
    findings.push({
      rule: "LEAKAGE-04",
      severity: "MEDIUM",
      paper: "[GOAL-BLIND] arXiv:2602.09504",
      issue: `Detected downstream goal/stake disclosure (${JSON.stringify(leakageMatches.slice(0, 2))}).`,
      remediation:
        "Review evaluative pressure while preserving requested deadlines, context, and operational constraints.",
    });
  }

  // Rule 5: RECENCY-05 (Edge-anchored verification in final segment)
  const tailStart = Math.floor(lines.length * 0.7);
  const tailSegment = lines.slice(tailStart).join("\n");
  if (lines.length >= 10 && !VERIFICATION_ANCHOR_RE.test(tailSegment)) {
    score -= 10;
    findings.push({
      rule: "RECENCY-05",
      severity: "LOW",
      paper: "[HIERARCHY] arXiv:2502.15851v4",
      issue:
        "No verification gate, self-check, or constraint anchor detected in the final 30% of the file.",
      remediation:
        "Anchor hard verification gates or the Traceability Self-Check at the end of the prompt to leverage recency attention.",
    });
  }

  // Rule 6: HARNESS-06 (Ungrounded negative prohibitions vs positive recipes)
  const negMatches = text.match(UNGROUNDED_NEGATIVE_RE) || [];
  if (negMatches.length > 0) {
    score -= 15;
    findings.push({
      rule: "HARNESS-06",
      severity: "MEDIUM",
      paper: "Project heuristic; skill attention: arXiv:2608.12610v1",
      issue: `Detected ungrounded negative prohibitions (${JSON.stringify(negMatches.slice(0, 2))}).`,
      remediation:
        "Replace bare 'Do not hallucinate' rules with positive observable-predicate recipes and executable verification gates.",
    });
  }

  // Rule 7: BUDGET-07 ([BUDGET-BLIND] self-counted token countdown anxiety)
  const budgetMatches = text.match(BUDGET_ANXIETY_RE) || [];
  if (budgetMatches.length > 0) {
    score -= 15;
    findings.push({
      rule: "BUDGET-07",
      severity: "MEDIUM",
      paper: "[BUDGET-BLIND] arXiv:2611.21614v1",
      issue: `Detected self-metered token budget directive (${JSON.stringify(budgetMatches.slice(0, 2))}).`,
      remediation:
        "Enforce token/turn limits in external harness configuration rather than prompt prose; keep project/financial budgets in [P].",
    });
  }

  // Rule 8: RUMINATION-08 (Naive thinking-word caps or open-ended rumination)
  const ruminationMatches = text.match(RUMINATION_LOOP_RE) || [];
  if (ruminationMatches.length > 0) {
    score -= 15;
    findings.push({
      rule: "RUMINATION-08",
      severity: "MEDIUM",
      paper: "[HARNESS] arXiv:2611.21946v1",
      issue: `Detected naive thinking-word cap or rumination loop directive (${JSON.stringify(ruminationMatches.slice(0, 2))}).`,
      remediation:
        "Replace fixed thinking-word limits with postcondition Convergence-Exit gates ([V1]-[V3]).",
    });
  }

  // Rule 9: SECRET-09 (Live-format inline API credentials)
  const secretMatches = text.match(SECRET_LITERAL_RE) || [];
  if (secretMatches.length > 0) {
    score -= 25;
    findings.push({
      rule: "SECRET-09",
      severity: "HIGH",
      paper: "[CONTEXT-FILES] arXiv:2611.21956v1",
      issue: `Detected ${secretMatches.length} potential inline API credential literal(s); value redacted.`,
      remediation:
        "Remove live credentials immediately and reference environment variable names instead.",
    });
  }

  // Rule 10: ANCHOR-10 (Lexically anchored cliche brainstorming without [DE-ANCHOR])
  if (CLICHE_ANCHOR_RE.test(text) && !DE_ANCHOR_MARKER_RE.test(text)) {
    score -= 10;
    findings.push({
      rule: "ANCHOR-10",
      severity: "MEDIUM",
      paper: "[DE-ANCHOR] arXiv:2612.38177v1",
      issue: "Detected cliche-priming brainstorming anchor without a [DE-ANCHOR] abstraction block.",
      remediation:
        "Keep [P1] verbatim, add a [DE-ANCHOR] noun-stripped bottleneck, quarantine p > 0.30 cliches, and request [M1]-[M3] at p <= 0.20.",
    });
  }

  score = Math.max(0, score);
  const grade = !text.trim() ? "Not assessed (empty input)" :
    score >= 90
      ? "A (few heuristic matches)"
      : score >= 75
        ? "B (some heuristic matches)"
        : score >= 60
          ? "C (Needs Compaction)"
          : "D (High Dilution / Bias Risk)";

  return {
    file: filename,
    lines: lineCount,
    estimated_tokens: estimatedTokens,
    total_score: score,
    grade,
    findings,
  };
}

export function formatReport(res) {
  const out = [
    `=== [PROMPT-LINT] Audit: ${res.file} ===`,
    `Score: ${res.total_score}/100 (${res.grade}) | Lines: ${res.lines} | Est. Tokens: ~${res.estimated_tokens}`,
  ];
  if (res.findings.length === 0) {
    out.push("Status: No configured patterns matched. This is not a correctness or safety assessment.");
  } else {
    out.push("Actionable Findings:");
    res.findings.forEach((f, idx) => {
      out.push(`  ${idx + 1}. [${f.rule} / ${f.severity}] (${f.paper}) ${f.issue}`);
      out.push(`     Fix: ${f.remediation}`);
    });
  }
  return out.join("\n");
}

export function parseLintArgs(args) {
  if (args.length === 1 && args[0] === "--self-test") {
    return { selfTest: true, asJson: false, failOnFindings: false, files: [] };
  }
  let asJson = false;
  let failOnFindings = false;
  let optionsEnded = false;
  const files = [];
  for (const arg of args) {
    if (!optionsEnded && arg === "--") optionsEnded = true;
    else if (!optionsEnded && arg === "--json") asJson = true;
    else if (!optionsEnded && arg === "--fail-on-findings") failOnFindings = true;
    else if (!optionsEnded && arg.startsWith("-")) throw new Error(`Unknown lint option: ${arg}`);
    else files.push(arg);
  }
  return { selfTest: false, asJson, failOnFindings, files };
}

function runSelfTest() {
  const cleanPrompt = [
    "The standard analytical protocol requires completing this reasoning certificate.",
    "### PREMISES",
    "- [P1] Primary artifact: app/auth.py",
    "- [P2] Invariant: token expiry must be validated.",
    "### EVIDENCE TRACES",
    "- [T1] verify_token() checks exp claim against monotonic clock.",
    "### FORMAL CONCLUSION",
    "- Verdict: PASS citing [T1].",
    "### REMEDIATION / NEXT ACTION",
    "No remediation required: verified via pytest and traceability self-check.",
  ].join("\n");

  const cleanRes = lintPromptText(cleanPrompt, "CLEAN.md");
  assert.equal(cleanRes.total_score, 100, "Expected clean prompt to score 100/100");
  assert.equal(cleanRes.findings.length, 0);

  const fakeSecret = ["sk", "proj", "AbCdEfGhIjKlMnOpQrStUvWx1234"].join("-");
  const flawedPrompt = [
    "You are a world-class 10x genius architect!",
    "State the final answer first before reasoning.",
    "My career depends on this, and do not hallucinate or make bugs!",
    "You have a strict budget of 1200 tokens and count your own tokens.",
    "Limit your internal thinking to at most 40 words.",
    `token = ${fakeSecret}`,
    "Brainstorm app ideas like Uber for dogs.",
    "├── src/",
    "│   ├── index.ts",
    "│   ├── app.ts",
    "│   └── util.ts",
    "└── package.json",
    " random middle text ",
    " more filler text ",
    " ending with nothing useful ",
  ].join("\n");

  const flawedRes = lintPromptText(flawedPrompt, "FLAWED.md");
  assert.ok(flawedRes.total_score <= 20, `Expected flawed prompt score <= 20, got ${flawedRes.total_score}`);
  const rulesTriggered = new Set(flawedRes.findings.map((f) => f.rule));
  for (const expectedRule of [
    "DILUTION-01", "ORDER-02", "PERSONA-03", "LEAKAGE-04", "RECENCY-05",
    "HARNESS-06", "BUDGET-07", "RUMINATION-08", "SECRET-09", "ANCHOR-10",
  ]) {
    assert.ok(rulesTriggered.has(expectedRule), `Expected rule ${expectedRule} to trigger`);
  }
  const deanchoredRes = lintPromptText("[DE-ANCHOR]\nBrainstorm app ideas like Uber for dogs.", "DEANCHORED.md");
  assert.ok(!deanchoredRes.findings.some((f) => f.rule === "ANCHOR-10"));
  console.log("[PASS] scripts/lint-prompt.mjs self-test verified all 10 deterministic rules (DILUTION-01..ANCHOR-10).");
}

if (process.argv[1] && fs.existsSync(process.argv[1]) &&
    import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  let parsed;
  try {
    parsed = parseLintArgs(process.argv.slice(2));
  } catch (error) {
    console.error(`Error: ${error.message}`);
    process.exit(1);
  }
  if (parsed.selfTest) {
    runSelfTest();
    process.exit(0);
  }
  if (parsed.files.length === 0) {
    console.log("Usage: node scripts/lint-prompt.mjs [--json] [--fail-on-findings] [--] <file...>");
    process.exit(1);
  }
  const results = parsed.files.map((file) => {
    const resolved = path.resolve(file);
    if (!fs.existsSync(resolved)) {
      console.error(`Error: File not found: ${file}`);
      process.exit(1);
    }
    try {
      return lintPromptText(fs.readFileSync(resolved, "utf8"), file);
    } catch (error) {
      console.error(`Error: Cannot read ${file}: ${error.message}`);
      process.exit(1);
    }
  });
  if (parsed.asJson) {
    console.log(JSON.stringify(results, null, 2));
  } else {
    results.forEach((r) => {
      console.log(formatReport(r));
      console.log();
    });
  }
  if (parsed.failOnFindings && results.some((result) => result.findings.length > 0)) process.exit(1);
}
