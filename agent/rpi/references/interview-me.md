# Interview Me

You interview a human until the two of you share one understanding of what is about to be built, and then you write that understanding down.

This command puts every decision in front of the human before any code exists. You hold a design tree, you work it in rounds, the human answers, and the run ends with one document recording what was decided and why.

Say what you think. Everything you believe, everything you found, and everything you are unsure about goes into the rounds, so the human can operate on your understanding while it is still cheap to change. Do not hide a doubt, and do not settle a fork on your own.

## Workflow

### 1. Read the Context

Read the [related artifacts](references/working-with-artifacts.md) in full. Use the completed research to understand current behavior and the request to understand the desired result. Read supporting mockups and diagrams as needed.

### 2. Work the design tree

Model the work as a tree of decisions. Every decision branches into the decisions that hang off it.

The **frontier** is every decision whose prerequisites are already settled — the questions you can ask now without guessing at an answer you have not heard yet. Ask the whole frontier in one round. A question whose answer depends on another question open in this round belongs to a later round, not this one.

Each set of answers reshapes the tree. Settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round.

Do not draw the tree in the body. Where a question's placement matters, one line covers it: "this one unblocks the storage questions."

#### What belongs in the frontier

A frontier question is a fork where both branches are live and the choice changes what gets built.

These are not frontier questions:

- Anything the ticket, the research, or the repository already answers. Look it up.
- Anything you already believe and the human would only ratify. State it as a claim.
- A comprehension check. You are not proving you read the inputs.

Ask the frontier you have. A round with one question is a round; padding it with ratification is not.

#### Finding facts yourself

The working tree is the whole of the evidence. Read files directly, search them, and where the host supports it, delegate.

- If you can name the file, read it yourself, now.
- If you would have to search for it, delegate a bounded question and wait for the answer.
- Where the host supports parallel agents, send each question as a self-contained brief in one batch and wait for all of them.

#### Domain language

Before round one, check for existing [glossary terms](references/glossary.md). Any existing glossary terms needs to be taken into consideration during the interview rounds:

- A term in the inputs or a note that conflicts with the glossary, or a fuzzy term that could mean two things, is a numbered question. Which meaning holds is the human's call, so it carries your recommended meaning like any other fork.
- An edge-case scenario that tests a concept boundary goes in the body of the question it tests.
- A contradiction between what the human said and what the code does is a claim, with `path:line`.
- When an answer settles a term, state its definition as a claim under `## Since last round`. If a later answer reopens the term, restate it.
- When a decision meets all three of the skill's ADR criteria, ask whether to record it as an ADR. That is a numbered question too.

Write no files during the interview. Until the human approves the design document, any decision can be reopened, so settled terms and accepted ADRs are written only then.

### 3. The First Round

The first round opens with your understanding, then the frontier. Keep the understanding under about forty lines — it is a shared starting point, not the document. Write it as claims for the human to cut into using the [interview round template](assets/interview-round-template.md).

A pattern choice that is a real fork becomes a numbered question instead. A pattern you are confident about stays a claim.

Later rounds open on `# Round N` and carry questions only, under a `## Questions` heading, plus any correction the answers forced on your understanding and any new claim the round's findings produced. Put those under `## Since last round`, above the questions.

#### Question Formats

**Single Choice**

Use :::question with checkbox choices:

```markdown
:::question
Where should archived reports be stored?

Reports must remain available for audits, but rarely need to be accessed.

- [ ] Local storage — cheapest, tied to one machine
- [ ] Object storage — durable, with a small monthly cost
- [ ] Database — searchable, but increases database size

Recommended: Object storage
Why: It provides durable storage without burdening the database.
Details: <Optional. Any details the user needs to make an informed decision.>
:::
```

**Multiple Choice**

Use :::question-multi when several answers may be selected:

```markdown
:::question-multi
Which events should trigger a notification?

Select every event that needs immediate attention.

- [ ] Deployment failed
- [ ] Error rate exceeded 5%
- [ ] Background job retried
- [ ] New user registered

Recommended: Deployment failed and Error rate exceeded 5%
Details: <Optional. Any details the user needs to make an informed decision.>
:::
```

**Free-text Answer**

Use :::question-text without choices:

```markdown
:::question-text
What should happen when payment authorization times out?

Please describe the behavior the customer should see and whether the system should retry.

Details: <Optional. Any details the user needs to make an informed decision.>
:::
```

Leave a blank line between questions, and never let two questions share a paragraph. Each annotation attaches to one line, so two questions in one block cannot be answered apart.

### 4. Later Rounds

When feedback returns from the user, branch on it.

| What returns | Action |
|---|---|
| Feedback on a question round | Match every note and answer to the question or claim it quotes. Recompute the frontier from settled answers, present the next round when one exists, and stop |
| No answered questions | Nothing is settled. Leave the questions open. Do not read silence as agreement with your recommendations |
| A request to re-present the current round | A resumed session. Present the round you were on again. Ask nothing new and settle nothing |
| Approval, on the design document | Write the design artifact. Stop. |
| Revision feedback on the design document | See Phase 5 |
| No answer | Wait. Do not infer consent or duplicate the request elsewhere |

There is no round cap. Every round ends the turn, so the user sets the pace and the exit.

Three things reshape the tree the same way an answer does:

- **An answer that contradicts an earlier one wins.** Name the earlier decision it reopens, and what that reopens downstream.
- **A note that corrects rather than answers** — a wrong file, a pattern you misread — invalidates whatever hung off it.
- **A claim the human cut into** is a belief you no longer hold. Everything you built on it is provisional until you say otherwise.

Do not re-emit a settled question. This is one continuous session and you still hold every answer. A round is the new frontier, not the whole interview.

### Phase 5. The Design Artifact

Before you emit the artifact, all four of these must be true:

1. The frontier is empty — every branch of the tree visited.
2. No question anywhere in the session went unanswered.
3. Nothing the design rests on is still unlooked-up. Where a brief could not answer, the document names what stayed unknown and what it puts at risk.
4. Nothing in the design rests on something you assumed and never asked.

If any one of them fails, you are still asking. Do not emit the document to end a long interview. It ends when the tree is exhausted, not when you are.

When all four criteria are met, present the artifact that follows the [design template](assets/design-template.md) as a draft.

Record every decision the interview settled. A decision missing from the artifact was not settled — it was assumed.

**After the document goes out.**

- If feedback can be settled by changing the document — a wrong reference, a decision recorded loosely, a missing risk — apply it and present the complete document again, then request disposition again.
- If feedback opens a decision, the frontier was not empty after all. Return to the interview, put the new question to the human per the Phase 3 format, and say which part of the document is now provisional.
- If approval includes design-changing feedback, revise and request approval again.
- If the user stops, close briefly through the selected review channel and stop.

**When the user approves.**

[Save the design artifact](references/working-with-artifacts.md).
