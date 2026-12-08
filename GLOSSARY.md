# Glossary

## Build namespace

The top-level PSC command group for implementation and delivery-stage workflows that consume approved planning artifacts.

## Feature planning

Implementation planning for new or changed observable behavior, using behavioral RED-first TDD cycles.

## Task planning

Implementation planning for behavior-preserving or non-behavioral work, using existing green tests and justified characterization Pins.

## Planning kind

The resolved value `feature` or `task` that selects the shared planning command before launch.

## Phase issue

A tracker child created from one approved pull request outline phase. Jira represents it as a Sub-task; Linear represents it as a sub-issue. Its key prefixes the matching phase title in the canonical outline.

## Plan set

All approved implementation plan files for one source issue, reviewed, dependency-validated, persisted, and replaced as one coordinated unit.

## Workspace root

The directory from which multi-repository planning launches. Candidate repositories are the directory itself when it is a Git repository or worktree, plus Git repositories or worktrees in its direct child directories; discovery never recurses farther.

## Eligible phase

An incomplete phase whose zero or one declared predecessor has reached the required implementation and draft-pull-request completion boundary.

## Implementation branch

The actual Git branch created through Worktrunk for one Phase issue and recorded in its plan for later same-repository dependency resolution.
