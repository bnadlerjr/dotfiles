---
description: Review a pull request with the PERFECT methodology — 7 principles applied in strict priority order
argument-hint: <PR-ID or PR-URL> [--no-local-tests]
allowed-tools: Bash, Read, Grep, Glob, Skill, mcp__plannotator__plannotator_inbox
---

# Review Code Perfectly

**Level 3 (Control Flow)** — Reviews a PR already checked out in the working directory, loads the language skills its changed files call for, judges the diff against 7 principles in strict priority order, and sends one guided review to the Plannotator Inbox: each finding sits in the chapter of the code it concerns, and the message body carries the verdicts and an index of every finding. Based on Daniil Bastrich's PERFECT methodology.

## Variables

- **PR_REF**: the first word of `$ARGUMENTS` — a PR URL (`https://github.com/org/repo/pull/42`) or a PR number (`42`). `cc-perfect-review` checks the PR out with worktrunk and starts this command in that worktree.
- **NO_LOCAL_TESTS**: true when `$ARGUMENTS` contains `--no-local-tests`. `cc-perfect-review` passes it when the repository has no `sync` hook or its `sync` failed, so dependencies or generated code may be missing.

## Instructions

- If PR_REF is empty, STOP and ask for it.
- Give every principle a verdict, even when it passes.
- Read the PR description and all general, review, and inline comments before judging the change. Use clarifications, constraints, and decisions as review context, but verify claims against the current PR head because comments may be stale.
- Every finding states the concrete problem, its impact, a `file:line` citation, and a proposed alternative. "This is bad" and "this could be better" are not findings.
- Cite lines as they appear in the file under `$REVIEW_DIR`, never as offsets read off `gh pr diff`. That worktree is the PR head commit, which is what GitHub's Files changed view numbers against.
- Write each finding in full exactly once: in its chapter, or in the message body when it has no place in the diff. The index only points to it.
- Separate blocking findings from non-blocking ones everywhere they are listed.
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

No match (Python, Go, Ruby, and so on): review with general knowledge and say in the message body that no specialized skill was consulted.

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

If NO_LOCAL_TESTS is true, do not install dependencies or run tests: judge Evidence from CI and the test code, and say in the message body that local tests were not run because the worktree setup did not complete. Otherwise identify the project test command from its config and run the relevant tests from `$REVIEW_DIR`.

### Step 6: Place the findings

1. Give each finding an ID, `<principle>.<n>`, numbered from 1 within its principle: `2.1` is the first Edge Cases finding. IDs are stable; the chapter, the index, and any follow-up reply all use the same one.
2. Mark each finding blocking or non-blocking. FAIL and NEEDS DISCUSSION findings are blocking; a CONCERN is blocking when you judge it so; Taste never is.
3. Place each finding:
   - **In a chapter** when it cites lines in the diff. It goes in the chapter whose diffs hold the file it cites.
   - **In the body** when it has no place in the diff: a Purpose gap, a missing test file, red CI, a requirement nobody implemented.

### Step 7: Send the review

Load the `plannotator_inbox` tool with tool search if it is deferred. If it is not available, print the review in chat in the order of the Review format below — body first, then each chapter's title, overview, and findings — and stop.

1. Call `plannotator_inbox` with `action: "get_guide_brief"` and follow its method to write a guide of the PR diff: chapters by logical change, ordered by importance. Use `gh pr diff $PR_NUMBER $REPO_FLAG` as the patch, unchanged, and copy file paths from it exactly. Put generated files in `unplacedFiles`.
2. Append each chapter's findings to its `overview`, in the chapter format below. This review overrides the brief's "not a findings list" calibration and its 2-6 sentence limit for overviews that carry findings; its voice rules, including no em dashes, still apply.
3. Call `submit_guide` with:
   - `guide` and `patch` from steps 1 and 2.
   - `thread`: `<REPO>#<PR_NUMBER>: <PR_TITLE> PERFECT review`, using the `title` returned in Step 1.
   - `project_path`: the main clone, `dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`. The worktree is deleted when the session ends.
   - `body`: the message body in the Review format below.
4. Show the chat the verdict table, the Recommendation, and the thread link.

Replies in that thread arrive in this session. Act on what they ask, for example posting a finding as a PR comment, and answer in the same thread.

## Severity

| Level | Meaning | Blocks merge? |
|---|---|---|
| FAIL | Critical — bugs, security, task not solved | Yes |
| NEEDS DISCUSSION | The task or the intended approach is unclear — unreviewable without the author | Yes |
| CONCERN | Significant — should fix, carries risk if not | Depends on context |
| PASS | No issues found for this principle | No |
| N/A | Not applicable (Taste only) | No |

## Finding format

One finding per defect, not per site. The same defect at several call sites is one finding that cites the other sites.

In a chapter, each finding is one short block:

````markdown
**2.1 · CONCERN · blocking** `lib/billing/invoice.ex:42` (also `:88`)
A `nil` customer reaches `Invoice.total/1`, which crashes the checkout request. Return `{:error, :no_customer}` before totalling.

```diff
- total = Invoice.total(customer)
+ with %Customer{} <- customer, do: Invoice.total(customer)
```
````

- The heading line: ID, severity, `blocking` or `non-blocking`, then the backticked citation (`path:line`, ranges `:42-50`) with line numbers from `$REVIEW_DIR`.
- One or two sentences: the problem and its impact, then the fix.
- Blocking findings add a fenced `diff` with `-`/`+` and only the context lines needed to place the change. No `@@` headers — invented hunk offsets mislead. No verbatim snippet: the diff renders beside the overview already.
- When the fix is not a localized edit, write `No localized patch` and say in one or two sentences what has to change. Never fabricate a diff to satisfy the format.
- Taste findings say they are opinion.

A finding in the body uses the same format, without a citation when it has none.

## Review format

The message body:

````markdown
**PR**: <URL> · **Author**: <author> · **Base**: <base-branch> <- <head-branch> · **Files changed**: <count> (+<additions> -<deletions>)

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

<The task as you understood it, in one or two sentences. Add one line each when they apply: no specialized skill was consulted; local tests were not run.>

### Not in the diff

<Body findings in the finding format, blocking first. Omit this heading when there are none.>

### Index

**Blocking**
- 2.1 Nil customer crashes checkout (chapter: Checkout guard)

**Non-blocking**
- 6.1 `calc` names no quantity (chapter: Invoice totals)
- 7.1 Prefer a pipeline in `build_lines/1`, opinion (chapter: Invoice totals)
````

The index lists every chapter finding, one line each: ID, a short title, and the chapter's exact title. Order each group by ID. Write `None.` under a group with no findings. Body findings are not repeated in the index.
