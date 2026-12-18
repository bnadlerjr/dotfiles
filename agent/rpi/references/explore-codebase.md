# Explore Codebase

Answer the research questions with facts from live code, tests, and available documentation. Explain what exists, how it works, and how its parts interact. Keep future design choices for the design phase.

## 1. Determine the Research Scope

Use either a research questions artifact or a direct question, such as `/rpi create research for how the electric collections connect to tanstack`. A direct question starts research immediately and produces one document answering that question. Match the depth to the question.

When using a research questions artifact, read it in full before delegating.

You have NO knowledge of what is being built. You only have questions to answer. Your output must be 100% factual — what exists, how it works, where it lives. Zero opinions, zero suggestions, zero implementation ideas.

## 2. Break the Questions into Research Areas

Group related questions into focused areas. Usually use two to six subagents, adapting to the scope.

Identify the components, directories, patterns, and dependencies each investigation covers. Track the investigations so every question gets an answer.

## 3. Investigate with Subagents

- **agents/codebase-locator** finds relevant code, configuration, and tests.
- **agents/codebase-analyzer** traces behavior, data flow, and component interactions.
- **agents/codebase-pattern-finder** finds existing examples and conventions.
- **agents/web-search-researcher** checks external sources and returns links with its findings.

Use an Explore agent when useful. Start with locating code where needed, then analyze the relevant implementations. Run independent investigations in parallel. Give each agent a bounded, read-only question and ask for concrete paths, line references, testing patterns, and supporting evidence.

Use available web or library-documentation tools for dependency questions. When web access is unavailable, note that limit and continue with code and local documentation.

## 4. Wait for Results and Synthesize the Findings

Wait for all investigations to finish before synthesizing. Check the evidence, resolve conflicting findings against live code, and connect results across components. Answer each research question with concrete evidence and verify the cited paths.

## 5. Write the Research Document

Use the [research artifact template](assets/research-template.md) to write a self-contained technical explanation organized around how the system works. Give findings sections headers that assert what is true. A reader should understand the main findings by skimming the headers alone.

For example, use "Workers restore pending jobs before accepting new work" rather than "Worker startup" or "How do workers restore jobs?" Lead with the finding, then support it with explanation, citations, and visuals. Organize sections by concept and describe what each part does before citing where it lives.

Use Mermaid diagrams, tables, call trees, component trees, contracts, signatures, and pseudocode where they make the structure clearer. Place each view beside the prose it supports. Keep the technical depth needed to answer every research question.

For each component, describe its current tests: file locations, unit/integration/end-to-end coverage, fixtures, mocks, and utilities. State when you found no tests. Include external source links and a grouped code-reference list with enough coverage to navigate the researched area.

Distinguish tests read from checks run. Support claims that a check passed with its command and observed result.

[Save](references/working-with-artifacts.md) the research artifact.

## 6. Handle Follow-Up Research

For follow-up requests, investigate as needed, verify the new findings, and weave them into the existing artifact in place.
