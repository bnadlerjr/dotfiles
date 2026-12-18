---
name: rpi
description: Research, plan, and implement a software feature or task.
license: MIT
compatibility:
metadata:
  author: bobnadler.com
  version: "0.1.0"
disable-model-invocation: true
---

# Research, Plan, and Implement

Help the user research a change, plan its design, and implement it.

## Workflow

### 1. Gather Context

Read any stories, tasks, etc. from [issue trackers](references/issue-trackers.md), look for [existing artifacts](references/working-with-artifacts.md).

### 2. Choose the Step

If the user requests a step, load the workflow for that step. For a task description with no requested step, start with brainstorming research questions. Refer to [the workflow guide](references/workflow-guide.md) when deciding what to do next.

Load the matching step workflow from `references/<step>`:

| Request                       | Step                            |
| ----------------------------- | ------------------------------- |
| Brainstorm Research Questions | `brainstorm-research-questions` |
| Explore Codebase              | `explore-codebase`              |
| Interview Me                  | `interview-me`                  |
| Interview Structure Solution  | `structure-solution`            |
| Outline Pull Requests         | `outline-pull-requests`         |
| Plan Feature                  | `plan-feature`                  |
| Plan Task                     | `plan-task`                     |
| Plan Bugfix                   | `plan-bugfix`                   |
| Implement Next Phase          | `implement-next-phase`          |
| Apply Suggestions             | `apply-suggestions`             |

### 3.Work With the User

Work with the user to complete the step. For steps that have artifact documents, [update the existing one](references/working-with-artifacts.md) by default. [Create one](references/working-with-artifacts.md) when needed or requested.

### 4. Suggest the Next Step

Suggest the next step in [the workflow](references/workflow-guide.md) if there is one.
