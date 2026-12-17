# Working with Artifacts

## Available Scripts

- **`artifact-dir`** -- creates or finds an artifact directory.
- **`artifact-save`** -- saves a Markdown artifact.
- **`gather-artifacts`** -- finds and reads artifacts for an issue.

## Find Existing Artifacts First

Before creating or updating an artifact for an issue, look for existing work:

```bash
scripts/gather-artifacts POPS-123
```

List paths without printing their contents when deciding which file to read or update:

```bash
scripts/gather-artifacts --list POPS-123
```

Include archived artifacts only when historical work is relevant:

```bash
scripts/gather-artifacts --archived POPS-123
```

For work without an issue, inspect the known artifact directory directly.

## Create or Find an Artifact Directory

### Jira Issue

Jira is the default tracker:

```bash
artifact_dir="$(scripts/artifact-dir POPS-123)"
```

### Linear Issue

Always identify Linear explicitly:

```bash
artifact_dir="$(scripts/artifact-dir --linear ENG-44)"
```

### Work Without an Issue

Provide a short description:

```bash
artifact_dir="$(scripts/artifact-dir --describe "Save approved artifacts")"
```

## Save a New Artifact

Write the document to a temporary Markdown file. Run `artifact-save` from the Git repository the artifact describes.

For Jira work:

```bash
scripts/artifact-save "$artifact_dir" research --tracker jira < "$document"
```

For Linear work:

```bash
scripts/artifact-save "$artifact_dir" plan --tracker linear < "$document"
```

For work without an issue, omit the tracker:

```bash
scripts/artifact-save "$artifact_dir" design < "$document"
```

Use a kebab-case artifact type. Common types include `research`, `design`, `structure`, `outline`, and `plan`.

## Update an Artifact

1. Locate the existing file with `gather-artifacts --list` or by listing its directory.
2. Read the document and apply the requested changes.
3. Save it with the same directory, type, qualifier, and tracker.

```bash
scripts/artifact-save "$artifact_dir" plan --tracker jira < "$updated_plan"
```

A successful replacement prints `replaced <path>` to standard error.

## Save More Than One Artifact of the Same Type

Use a qualifier only when separate artifacts of the same type must coexist:

```bash
scripts/artifact-save "$artifact_dir" plan \
  --qualifier api \
  --tracker linear \
  < "$api_plan"

scripts/artifact-save "$artifact_dir" plan \
  --qualifier web \
  --tracker linear \
  < "$web_plan"
```

Do not add a qualifier when the new document is a revision of the existing artifact.

## Read Artifacts

Gather all context for an issue:

```bash
scripts/gather-artifacts ENG-44
```

When only some artifacts are relevant, list the paths and read the selected files with the normal file-reading tool:

```bash
scripts/gather-artifacts --list ENG-44
```

## Report the Result

After saving, report:

- The saved path printed on standard output.
- Whether an existing file was replaced.
- Any warning printed on standard error.
- For newly created work without an issue, the new directory name.

## Failure Handling

- Carry Jira or Linear context into both `artifact-dir` and `artifact-save`. Never guess the tracker.
- If `artifact-dir` fails, stop and report its diagnostic.
- If `artifact-save` fails, stop and report its diagnostic.
- A `ParentIssue left out` warning is non-fatal. Report the warning with the saved path.
- These scripts do not archive or delete artifacts. Do not move or remove artifacts unless the workflow or user explicitly requests it.
