---
description: Review a pull request with the PERFECT methodology — 7 principles applied in strict priority order
argument-hint: <PR-ID or PR-URL>
allowed-tools: Bash, Read, Write, Grep, Glob, Skill, mcp__plannotator__plannotator_inbox
---

# Review Code Perfectly

**Level 3 (Control Flow)** — Reviews a PR already checked out in the working directory, loads the language skills its changed files call for, judges the diff against 7 principles in strict priority order, and sends a guided review plus the full report to the Plannotator Inbox. Based on Daniil Bastrich's PERFECT methodology.

## Variables

- **PR_REF**: `$ARGUMENTS` — a PR URL (`https://github.com/org/repo/pull/42`) or a PR number (`42`). `cc-perfect-review` checks the PR out with worktrunk and starts this command in that worktree.

## Instructions

- If PR_REF is empty, STOP and ask for it.
- Report every principle, even when it passes.
- Read the PR description and all general, review, and inline comments before judging the change. Use clarifications, constraints, and decisions as review context, but verify claims against the current PR head because comments may be stale.
- Every finding states the concrete problem, its impact, a `file:line` citation, and a proposed alternative. "This is bad" and "this could be better" are not findings.
- Cite lines as they appear in the file under `$REVIEW_DIR`, never as offsets read off `gh pr diff`. That worktree is the PR head commit, which is what GitHub's Files changed view numbers against.
- Every blocking issue also gets an entry in the report's Blocking issues section.
- Separate blocking issues from non-blocking suggestions in every section.
- Cap Taste at 3 items and mark them non-blocking.
- Skip generated files (lock files, compiled output, snapshots) and binary assets.
- Review the code, not the author, and not team process.
- Never approve on "LGTM" alone — demonstrate that you understood the change.
- Never remove the worktree. Follow-up replies from the Inbox need the code; `cc-perfect-review` removes it when the session ends.

## Workflow

### Step 1: Confirm the checkout and read the PR

```bash
# Parses PR_REF into PR_NUMBER, plus OWNER and REPO for a URL.
eval "$(gh-pr-parse <PR_REF>)"
if [ -z "${OWNER:-}" ]; then
    OWNER=$(gh repo view --json owner --jq .owner.login)
    REPO=$(gh repo view --json name --jq .name)
fi
REPO_FLAG="--repo ${OWNER}/${REPO}"
REVIEW_DIR=$(git rev-parse --show-toplevel)

# The working directory must be the PR head. STOP and say so if these differ.
git -C "$REVIEW_DIR" rev-parse HEAD
gh pr view $PR_NUMBER $REPO_FLAG --json headRefOid --jq .headRefOid

gh pr view $PR_NUMBER $REPO_FLAG --json title,body,author,files,additions,deletions,baseRefName,headRefName,url,state,reviewDecision,comments,reviews
gh api "repos/${OWNER}/${REPO}/pulls/${PR_NUMBER}/comments" --paginate
gh pr diff $PR_NUMBER $REPO_FLAG
gh pr view $PR_NUMBER $REPO_FLAG --json files --jq '.files[].path'
```

URL parsing is deterministic — `gh-pr-parse` handles it, not you.

### Step 2: Read the changed files

Read each changed file in full from `$REVIEW_DIR/<path>`. Grep and Glob within `$REVIEW_DIR` for the related code the diff depends on.

### Step 3: Load language skills

Match the changed paths against this table and invoke every matching skill with the Skill tool. Deduplicate — load each skill once.

| Path pattern | Skills |
|---|---|
| `.ex`, `.exs` | `developing-elixir` |
| `_test.exs` | `developing-elixir`, `testing-elixir` |
| `.ts`, `.tsx`, `.js`, `.jsx` | `developing-typescript` |
| `.test.ts(x)`, `.spec.ts(x)` | `developing-typescript`, `testing-react-with-vitest` |
| `.sh`, `.bash`, `Makefile` | `developing-bash` |

The loaded skills supply the language-specific half of each principle: idioms and anti-patterns for Form, language gotchas for Edge Cases, performance and security patterns for Reliability, naming conventions for Clarity, and testing patterns for Evidence.

No match (Python, Go, Ruby, and so on): review with general knowledge and state in the report that no specialized skill was consulted.

### Step 4: Apply the principles

Work through all 7 in order. Priority descends with the number — 1 is critical, 2-3 high, 4-5 medium, 6 low, 7 non-blocking. A Purpose failure outranks every Clarity nit, and a PR that fails Purpose has zero value however clean its code is.

#### 1. Purpose — the code solves the task

Read the PR description, linked ticket, and comments to establish the task. Comments may clarify requirements, explain constraints, record decisions, or identify intentionally deferred work that changes how the diff should be judged. Resolve conflicting or stale comments in favor of the current description, code, and latest explicit decision. If the task is still unclear, flag that immediately; you cannot review code without knowing what it should do. Sketch your own approach first, then compare it against the implementation.

Look for: missing requirements, partial implementation, scope creep beyond the task, a different problem solved than the one described, a refactor that changes behavior when it should not, and unstated assumptions that affect correctness.

#### 2. Edge Cases — corner cases are handled

| Category | Examples |
|---|---|
| Business | Unusual but valid input combinations, boundary values at and around a threshold, omitted requirements ("user has no orders"), race conditions in concurrent workflows |
| Technical | nil/null/undefined where presence is assumed, empty collections, integer overflow and float precision, very large or very small inputs, Unicode and whitespace-only strings, time zones and DST and leap years, network timeouts and partial responses |
| "Impossible" | Unreachable-looking but dangerous states, optional values read without a presence check, enums treated as exhaustive against future additions, default branches that silently swallow unexpected values |

For each function and branch in the diff, ask what input would break it. Check nil handling on everything from a database, an API, or user input, and verify error paths, not only happy paths.

#### 3. Reliability — no performance or security issues

| Performance | Security |
|---|---|
| Time complexity against expected volume — O(n²) on 10 items is fine, on 100,000 it is not | Input validated before use |
| Whole datasets in memory where streaming works | Raw string interpolation in queries (SQL injection) |
| N+1 queries — database calls inside loops | User content rendered unsanitized (XSS) |
| Queries on unindexed columns of large tables | Secrets in code, logs, or error messages |
| Cached data never invalidated when the source changes | Missing permission checks on sensitive operations |
| Repeated computation and redundant API calls | User-controlled file paths (path traversal) |
| | API calls without timeout, retry, or error handling |

#### 4. Form — the code aligns with design principles

High Cohesion / Low Coupling is the foundational principle; SOLID, KISS, and DRY are specific interpretations of it. Ask whether each unit has a single focused purpose and whether modules can change independently on explicit, minimal dependencies.

Look for: a new class or function doing unrelated things, higher-level modules depending on concrete implementations instead of abstractions, true logic duplication, premature abstraction before multiple concrete use cases exist, and layering violations such as UI code reaching into the database.

Design is subjective, so a Form finding needs more than a label. "This violates SRP" is not enough — give the concrete cost ("if billing rules change you must also modify the notification module, because they share mutable state"), propose a direction, and name the trade-off. Similar-looking code that varies for different reasons is not a DRY violation. Where no project convention exists and the current approach works, defer to the author.

#### 5. Evidence — tests and CI pass

Review test code with these same principles.

Verify that CI passes (a red PR is not ready for review), that new logic has new tests and modified logic has updated tests, and that the tests are worth having: behavior over implementation, edge cases from principle 2 covered, names that state scenario and expected outcome, meaningful assertions rather than "does not throw".

Test anti-patterns: tests that break on refactors that change no behavior, over-mocking that leaves the test proving nothing, `if (process.env.TEST)` hooks in production code instead of naturally testable design, and happy-path-only coverage.

#### 6. Clarity — the code communicates intent

Code should be readable diagonally.

Look for: names that do not communicate purpose, illogical file organization, functions over 50 lines that need decomposition (algorithms excepted), nesting past 3 levels where guard clauses and early returns would help, unrelated statements interleaved, public API buried under private helpers, and comments explaining WHAT instead of WHY.

Keep clarity findings proportional — do not rewrite the PR for style. Where no agreed convention exists and the code is not explicitly unclear, defer to the author.

#### 7. Taste — personal preferences

Never blocking — the author may decline any of these without justification. Give reasoning and a constructive proposal anyway: "I'd prefer X because…", not "I'd prefer X". A taste item worth standardizing belongs in a team-convention proposal, raised separately from the PR.

### Step 5: Check CI and tests

```bash
gh pr checks $PR_NUMBER $REPO_FLAG
```

Identify the project test command from its config and run the relevant tests from `$REVIEW_DIR` when they can run locally.

### Step 6: Write the report

Write the full report below to `${TMPDIR:-/tmp}/perfect-review-<REPO>-<PR_NUMBER>.md` with the Write tool.

If the `plannotator_inbox` tool is not available in this session (load it with tool search first if it is deferred), print the full report in the chat instead and stop. Skip Step 7.

### Step 7: Send the review to the Plannotator Inbox

1. Call `plannotator_inbox` with `action: "get_guide_brief"` and follow its method to write a guide of the PR diff: chapters by logical change, ordered by importance. Use `gh pr diff $PR_NUMBER $REPO_FLAG` as the patch, unchanged, and copy file paths from it exactly. Put generated files in `unplacedFiles`.
2. End the overview of each chapter whose code has findings with one callout line naming them by their number in the report, for example `> [!WARNING]` followed by "Blocking issue 2 is in this part." Name non-blocking findings by principle ("Edge Cases and Clarity findings are in this part.") and suggestions by their Top suggestions number. Chapters with no findings get no callout.
3. Call `submit_guide` with:
   - `guide` and `patch` from steps 1 and 2.
   - `thread`: `<REPO>#<PR_NUMBER>: <PR_TITLE> PERFECT review`, using the `title` returned in Step 1.
   - `project_path`: the main clone, `dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`. The worktree is deleted when the session ends.
   - `body`: the Summary verdict table and the Recommendation line from the report.
4. Reply in the same thread (`send_message` with `reply_to` set to the guide's message id) with the report file in `attachments` and one line: the full PERFECT report, with line comments welcome.
5. Show the chat the Summary verdict table, the Recommendation, and the thread link. Do not print the full report in the chat.

Replies in that thread arrive in this session. Act on what they ask, for example posting a finding as a PR comment, and answer in the same thread.

## Severity

| Level | Meaning | Blocks merge? |
|---|---|---|
| FAIL | Critical — bugs, security, task not solved | Yes |
| NEEDS DISCUSSION | The task or the intended approach is unclear — unreviewable without the author | Yes |
| CONCERN | Significant — should fix, carries risk if not | Depends on context |
| PASS | No issues found for this principle | No |
| N/A | Not applicable (Taste only) | No |

## Blocking issue detail

Every FAIL and NEEDS DISCUSSION finding, plus any CONCERN you judge blocking, gets one entry in the report's Blocking issues section. Order by principle number, so Purpose failures lead, and number from 1.

One entry per defect, not per site. The same defect at several call sites is one entry that cites the other sites and shows one representative diff.

| Part | Rule |
|---|---|
| Citation | Backticked `path/to/file.ex:42`, ranges `:42-50`. Line numbers from `$REVIEW_DIR`, never from `gh pr diff`. |
| Snippet | Copied verbatim from `$REVIEW_DIR/<path>`, at most 10 lines, in a language-tagged fence. A paraphrase is not findable on the GitHub page. Use a four-backtick fence when the copied lines contain a fence of their own. |
| Description | One or two sentences naming the underlying concern. The reasoning is already in the principle section above — do not restate it. |
| Diff | A fenced `diff` with `-`/`+` and only the context lines needed to place the change. No `@@` headers — invented hunk offsets mislead. |

When the fix is not a localized edit — the PR solves a different problem, a test file is missing entirely, the approach needs the author — omit the diff fence, write `No localized patch`, and state in one or two sentences what has to change. Never fabricate a diff to satisfy the format.

## Report

````markdown
# PERFECT Review: PR #<ID> — <PR Title>

**PR**: <URL>
**Author**: <author>
**Base**: <base-branch> <- <head-branch>
**Files changed**: <count> (+<additions> -<deletions>)

---

## 1. Purpose

**Verdict**: PASS | FAIL | NEEDS DISCUSSION

<The task, as understood from the PR description or linked ticket>

<How the implementation approaches it, and any gap between the two>

### Findings
- **[file:line]**: <finding with reasoning>

---

## 2. Edge Cases

**Verdict**: PASS | CONCERN | FAIL

### Findings
- **[file:line]**: <the case, why it matters, proposed handling>

---

## 3. Reliability

**Verdict**: PASS | CONCERN | FAIL

### Findings
- **[file:line]**: <performance or security concern with reasoning>

---

## 4. Form

**Verdict**: PASS | CONCERN | FAIL

### Findings
- **[file:line]**: <design concern with concrete cost and an alternative>

---

## 5. Evidence

**Verdict**: PASS | CONCERN | FAIL

<CI status and coverage assessment>

### Findings
- **[file:line]**: <test gap or test quality issue>

---

## 6. Clarity

**Verdict**: PASS | CONCERN

### Findings
- **[file:line]**: <clarity issue with a suggested improvement>

---

## 7. Taste

**Verdict**: N/A (non-blocking)

### Suggestions (non-blocking)
- **[file:line]**: <preference, marked as opinion>

---

## Summary

| Principle | Verdict |
|-----------|---------|
| Purpose | PASS/FAIL/NEEDS DISCUSSION |
| Edge Cases | PASS/CONCERN/FAIL |
| Reliability | PASS/CONCERN/FAIL |
| Form | PASS/CONCERN/FAIL |
| Evidence | PASS/CONCERN/FAIL |
| Clarity | PASS/CONCERN |
| Taste | N/A |

**Recommendation**: APPROVE / REQUEST CHANGES / NEEDS DISCUSSION

### Blocking issues

<"None." when there are none, otherwise one numbered block per issue:>

#### 1. <short title> — <principle>

`<path>:<line>` (also `<path>:<line>`, `<path>:<line>` for the same defect elsewhere)

```<language>
<snippet copied verbatim from $REVIEW_DIR/<path>>
```

<one or two sentences naming the concern>

```diff
- <current>
+ <replacement>
```

### Top suggestions (non-blocking)

1. <suggestion summary>
````
