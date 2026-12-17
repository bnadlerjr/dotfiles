# Working with Issue Trackers

Use Jira or Linear to read issues, search work, and make requested tracker changes.

## Contents

- [Choose the Tracker](#choose-the-tracker)
- [Jira](#jira)
- [Linear](#linear)
- [Gather Context Safely](#gather-context-safely)

## Choose the Tracker

An issue key such as `ENG-123` does not identify its tracker. Determine the tracker from the request, linked issue URL, or existing workflow context. If it remains ambiguous, request the tracker instead of probing both systems.

## Jira

Jira operations use [`jira-cli`](https://github.com/ankitpokhrel/jira-cli).

### Verify Access

```bash
jira me
```

If this fails, report that `jira init` is required to configure authentication.

### Read an Issue

Use raw output when gathering context for an agent:

```bash
jira issue view PROJ-123 --raw
```

Extract the issue's key, title, description, status, issue type, labels, parent, project, priority, and assignee when present. Preserve issue wording when quoting requirements or acceptance criteria.

Confirm that the returned key matches the requested key. Stop and report the diagnostic if the issue is missing or the response cannot be read.

### Search for Issues

Use JQL for targeted searches:

```bash
jira issue list --jql "assignee = currentUser() AND status = 'In Progress'"
```

Use `--plain --no-headers` when output will be parsed by another command.

### Change an Issue

The commands in this section modify external state. Run them only when the task calls for the corresponding change. Prefer non-interactive commands with explicit values.

Assign the current user and start work:

```bash
jira issue assign PROJ-123 "$(jira me)"
jira issue move PROJ-123 "In Progress"
```

Edit core fields with `jira issue edit`:

```bash
jira issue edit PROJ-123 --summary "Updated summary"
jira issue edit PROJ-123 --body "Updated description"
jira issue edit PROJ-123 --priority High
jira issue edit PROJ-123 --assignee "$(jira me)"
jira issue edit PROJ-123 --label "backend"
jira issue edit PROJ-123 --parent PROJ-100
```

Before changing status, inspect the available transitions:

```bash
jira issue transitions PROJ-123
```

Complete work and add a comment:

```bash
jira issue move PROJ-123 "Done" --resolution "Fixed"
jira issue comment add PROJ-123 -b"Completed in PR #123"
```

Write long comments or descriptions to a temporary file instead of embedding multiline text in the command.

### Create an Issue

Create Jira issues non-interactively with explicit fields:

```bash
jira issue create --no-input \
  -pPROJ \
  -tTask \
  -s"Investigate export timeout" \
  -b"Find the cause and recommend a fix"
```

Create a subtask by supplying its parent:

```bash
jira issue create --no-input \
  -pPROJ \
  -tSub-task \
  -P"PROJ-123" \
  -s"Add timeout telemetry"
```

## Linear

Linear operations use [`linearis`](https://www.npmjs.com/package/linearis).

### Verify Access

```bash
npx -y linearis teams list
```

If this fails, report that a Linear personal API key is required. It can be saved to `~/.linear_api_token` or provided through `LINEAR_API_TOKEN`.

### Read an Issue

```bash
npx -y linearis issues read ENG-123
```

`linearis` returns JSON. Extract the issue's identifier, URL, title, description, status, labels, parent, team, priority, and assignee when present. Preserve issue wording when quoting requirements or acceptance criteria.

Confirm that the returned identifier matches the requested identifier. Stop and report the diagnostic if the issue is missing or the response cannot be read.

### Search for Issues

Scope searches by team or project when possible:

```bash
npx -y linearis issues search "authentication" --team "Engineering"
npx -y linearis issues search "migration" --project "Platform Upgrade"
```

Use `jq` to select or transform JSON output:

```bash
npx -y linearis issues search "" --team "Engineering" \
  | jq '[.[] | select(.status.name == "In Progress")]'
```

Check available teams, labels, projects, or cycles before using names supplied from uncertain context.

### Discover Valid Values

```bash
npx -y linearis teams list | jq '.[].name'
npx -y linearis labels list --team "Engineering" | jq '.[].name'
npx -y linearis projects list | jq '.[].name'
npx -y linearis users list --active | jq '.[] | {name, id}'
```

Use the returned user ID when an operation requires an assignee.

### Create an Issue

A Linear issue requires a team:

```bash
npx -y linearis issues create "Investigate export timeout" \
  --team "Engineering" \
  --assignee USER_ID \
  --description "Find the cause and recommend a fix"
```

Create a sub-issue, then set its parent:

```bash
npx -y linearis issues create "Add timeout telemetry" --team "Engineering"
npx -y linearis issues update ENG-124 --parent-ticket ENG-123
```

Replace `ENG-124` with the identifier returned by the create command.

### Change an Issue

The commands in this section modify external state. Run them only when the task calls for the corresponding change.

Update core fields:

```bash
npx -y linearis issues update ENG-123 --status "In Progress"
npx -y linearis issues update ENG-123 --priority 2
npx -y linearis issues update ENG-123 --labels "backend,urgent"
npx -y linearis issues update ENG-123 --labels "frontend" --label-by replacing
npx -y linearis issues update ENG-123 --parent-ticket ENG-100
```

Complete work and add a comment:

```bash
npx -y linearis issues update ENG-123 --status "Done"
npx -y linearis comments create ENG-123 --body "Completed in PR #456"
```

Linear priorities use an inverted numeric scale: `0` is no priority, `1` is urgent, and `4` is low. Verify the intended value before changing priority.

For label updates, specify whether labels are being added, replaced, or removed. Write long descriptions or comments to a temporary file before passing them to the CLI.

## Gather Context Safely

1. Determine the tracker without guessing.
2. Verify authentication before relying on tracker data.
3. Follow the parent issue when it contains requirements needed to understand the work.
4. Report authentication failures, missing issues, malformed responses, and rejected transitions with the command's diagnostic.
