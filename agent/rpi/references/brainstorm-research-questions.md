# Brainstorm Research Questions
Transform a ticket/task description into focused research questions that will guide objective codebase exploration.

## Purpose
Research quality degrades when the model knows what you're building. It injects opinions into what should be objective facts. This step acts as a "query planner": translate the ticket into questions that touch all relevant code, then hand ONLY the questions to a research step. The ticket stays hidden from research.

## Workflow

### 1. Read the Request

Read the files and sources that are named in full. Preserve exact paths, package names, repository names, and URLs as context pointers for the research agent.

### 2. Check Enough Context to Ask Good Questions

Do lightweight research to locate the relevant code and understand the request. Use subagents where useful:

**agents/codebase-locator** finds related source files, configuration, and tests.
**agents/codebase-analyzer** explains current behavior and interactions with file and line references.
**agents/codebase-pattern-finder** finds related implementations and conventions.
**agents/web-search-researcher** checks external web sources and library documentation when needed.

If an Explore agent/tool is available, you can use that too.

Use available web or library-documentation tools for external questions. When web access is unavailable, note that limit and continue with code and local documentation.

Keep this pass small; the next research session does the full investigation.

### 3. Draft Current-State Questions

Ask what exists, where it lives, and how it works today. Cover the relevant behavior, data flow, tests, constraints, edge cases, and library capabilities. Frame each question as a descriptive question about the existing system, keeping future design choices for the design phase.

Use concrete starting points: "In packages/ui, how does the theme reach shared components?" or "How does the worker recover queued jobs after a restart?"

Usually write two to seven questions, with more when the task warrants it. Match the scope and depth to the task.

For frontend work, include the existing design system: components, colors and hex codes, typography, spacing, borders, shadows, and theming. This gives later mockups the project's visual conventions.

### 4. Save the Questions

Save the questions as [an artifact](references/working-with-artifacts) using the [question template](assets/research-questions-template.md).

### 5. Launch the Research

Don't wait for the user to review the questions. [Start research](references/explore-codebase.md) right away in a fresh agent, passing ONLY the research questions artifact. If you can't start a fresh agent, finish with the suggested research command for a new session.
