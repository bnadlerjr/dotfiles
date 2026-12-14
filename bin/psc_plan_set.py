"""Parse, validate, select, and update PSC implementation plan sets."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

ISSUE_RE = r"[A-Z][A-Z0-9]*-\d+"
PLAN_RE_TEMPLATE = r"^{issue}-plan(?:-([a-z0-9]+(?:-[a-z0-9]+)*))?\.md$"
PHASE_RE = re.compile(
    rf"^## Phase ([0-9]+):[ \t]*({ISSUE_RE})[ \t]+(.+)$", re.MULTILINE
)
RAW_PHASE_RE = re.compile(r"^## Phase (?!Dependencies\s*$).*$", re.MULTILINE)
GITHUB_REMOTE_RE = re.compile(
    r"^(?:(?:(?:git|ssh|https?)://)(?:git@)?github\.com/|git@github\.com:)"
    r"([^/\s]+/[^/\s]+?)(?:\.git)?/?$"
)
REPOSITORY_RE = re.compile(
    r"^\*\*Repository:\*\*\s*([^\s/]+/[^\s/]+)\s*$", re.MULTILINE
)
STATE_RE = re.compile(
    r"^### Implementation State\s*$\n\n"
    r"^\*\*Branch:\*\*\s*(\S.*)\n\s*"
    r"^\*\*Draft pull request:\*\*\s*(\S.*)$",
    re.MULTILINE,
)
CHECKBOX_RE = re.compile(r"^- \[([ x])\]\s+.+$", re.MULTILINE)
GITHUB_PR_RE = re.compile(
    r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pull/\d+$"
)
INVALID_BRANCH_TEXT = {"tbd", "none", "n/a", "—", "unknown"}
# Planner agents write any of these for a phase with no predecessor.
NO_DEPENDENCY_TEXT = {"—", "none", ""}


def _valid_branch_name(branch: str) -> bool:
    components = branch.split("/")
    return not (
        branch in {"", "@", "HEAD"}
        or branch.startswith(("-", ".", "/"))
        or branch.endswith((".", "/"))
        or ".." in branch
        or "@{" in branch
        or "//" in branch
        or re.search(r"[\x00-\x20\x7f~^:?*\[\\]", branch)
        or any(
            not component or component.startswith(".") or component.endswith(".lock")
            for component in components
        )
    )


def valid_github_pr_url(url: str) -> bool:
    return GITHUB_PR_RE.fullmatch(url) is not None


def github_repository(remote: str) -> str | None:
    match = GITHUB_REMOTE_RE.fullmatch(remote.strip())
    return None if match is None else match.group(1)


class PlanSetError(ValueError):
    """The persisted plan set cannot be selected or updated safely."""


class PhaseStatus(Enum):
    NOT_STARTED = "not-started"
    IN_PROGRESS = "in-progress"
    LAUNCHED = "launched"
    DEPENDENCY_COMPLETE = "dependency-complete"


@dataclass(frozen=True)
class ImplementationState:
    branch: str | None
    draft_pull_request: str | None


@dataclass(frozen=True)
class PlanPhase:
    key: str
    number: int
    title: str
    repository: str
    dependency: str | None
    required_checkboxes_complete: bool
    state: ImplementationState
    plan_path: Path


@dataclass(frozen=True)
class PlanMember:
    path: Path
    qualifier: str | None
    repository: str
    phases: tuple[PlanPhase, ...]


@dataclass(frozen=True)
class PlanSet:
    source_issue: str
    members: tuple[PlanMember, ...]
    phases: Mapping[str, PlanPhase]


def _issue_dir(issue_key: str, env: Mapping[str, str]) -> Path:
    root = Path(
        env.get("CLAUDE_DOCS_ROOT", "").strip()
        or Path.home() / "Dropbox" / "vimwiki" / "claude-artifacts"
    ).expanduser()
    if not root.is_dir():
        raise PlanSetError(f"artifact vault does not exist: {root}")
    matches = sorted(
        path
        for path in root.iterdir()
        if path.is_dir()
        and (path.name == issue_key or path.name.startswith(f"{issue_key}-"))
    )
    if not matches:
        raise PlanSetError(f"canonical plan artifact not found for {issue_key}")
    if len(matches) > 1:
        raise PlanSetError(f"multiple active artifact folders for {issue_key}")
    return matches[0]


def _frontmatter_and_body(path: Path) -> tuple[list[str], str]:
    try:
        text = path.read_text()
    except (OSError, UnicodeError) as error:
        raise PlanSetError(f"cannot read plan artifact {path}: {error}") from error
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise PlanSetError(f"plan artifact {path} has malformed frontmatter")
    try:
        closing = lines.index("---", 1)
    except ValueError as error:
        raise PlanSetError(f"plan artifact {path} has malformed frontmatter") from error
    body = "\n".join(lines[closing + 1 :]) + "\n"
    if not body.strip():
        raise PlanSetError(f"plan artifact {path} has an empty body")
    return lines[1:closing], body


def _frontmatter_repository(lines: Sequence[str], path: Path) -> str:
    if sum(line == "Repositories:" for line in lines) != 1:
        raise PlanSetError(
            f"plan artifact {path} must contain exactly one frontmatter Repositories field"
        )
    repositories = []
    in_repositories = False
    for line in lines:
        if line == "Repositories:":
            in_repositories = True
            continue
        if in_repositories:
            if line.startswith("  - "):
                repositories.append(line[4:].strip())
                continue
            if line and not line.startswith(" "):
                break
    if len(repositories) != 1:
        raise PlanSetError(
            f"plan artifact {path} must name exactly one frontmatter repository"
        )
    return repositories[0]


def _section(body: str, heading: str) -> str | None:
    match = re.search(
        rf"^### {re.escape(heading)}\s*$\n(.*?)(?=^### |^## Phase |\Z)",
        body,
        re.MULTILINE | re.DOTALL,
    )
    return None if match is None else match.group(1)


def _dependency_rows(body: str, path: Path) -> dict[str, str | None]:
    matches = list(
        re.finditer(
            r"^## Phase Dependencies\s*$\n(.*?)(?=^## (?!Phase Dependencies)|\Z)",
            body,
            re.MULTILINE | re.DOTALL,
        )
    )
    if len(matches) != 1:
        raise PlanSetError(
            f"plan {path} must contain exactly one Phase Dependencies table"
        )
    table = matches[0].group(1)
    lines = [
        line.strip() for line in table.splitlines() if line.strip().startswith("|")
    ]
    if len(lines) < 3 or [cell.strip() for cell in lines[0].strip("|").split("|")] != [
        "Phase issue",
        "Depends On",
    ]:
        raise PlanSetError(f"plan {path} has malformed Phase Dependencies table")
    separator = [cell.strip() for cell in lines[1].strip("|").split("|")]
    if separator != ["---", "---"]:
        raise PlanSetError(f"plan {path} has malformed dependency table separator")
    rows: dict[str, str | None] = {}
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 2 or re.fullmatch(ISSUE_RE, cells[0]) is None:
            raise PlanSetError(f"plan {path} has malformed dependency row: {line}")
        key = cells[0].upper()
        if key in rows:
            raise PlanSetError(f"plan {path} has duplicate dependency row for {key}")
        dependency = (
            None if cells[1].lower() in NO_DEPENDENCY_TEXT else cells[1].upper()
        )
        if dependency is not None and re.fullmatch(ISSUE_RE, dependency) is None:
            raise PlanSetError(f"plan {path} has malformed dependency for {key}")
        rows[key] = dependency
    return rows


def _parse_state(phase_body: str, key: str, path: Path) -> ImplementationState:
    state_headings = list(
        re.finditer(r"^### Implementation State\s*$", phase_body, re.MULTILINE)
    )
    matches = list(STATE_RE.finditer(phase_body))
    if len(state_headings) != 1 or len(matches) != 1:
        raise PlanSetError(
            f"phase {key} in {path} must contain exactly one Implementation State"
        )
    headings = list(re.finditer(r"^### (.+?)\s*$", phase_body, re.MULTILINE))
    overview_indexes = [
        index
        for index, heading in enumerate(headings)
        if heading.group(1) == "Overview"
    ]
    state_index = next(
        (
            index
            for index, heading in enumerate(headings)
            if heading.group(1) == "Implementation State"
        ),
        None,
    )
    work_indexes = [
        index
        for index, heading in enumerate(headings)
        if heading.group(1) in {"TDD Cycles", "Steps"}
    ]
    if (
        len(overview_indexes) != 1
        or state_index is None
        or state_index != overview_indexes[0] + 1
        or len(work_indexes) != 1
        or work_indexes[0] <= state_index
    ):
        raise PlanSetError(
            f"phase {key} in {path} must place Implementation State immediately after Overview"
        )
    if (
        len(re.findall(r"^\*\*Branch:\*\*", phase_body, re.MULTILINE)) != 1
        or len(re.findall(r"^\*\*Draft pull request:\*\*", phase_body, re.MULTILINE))
        != 1
    ):
        raise PlanSetError(
            f"phase {key} in {path} has duplicate implementation-state fields"
        )
    branch_raw, pr_raw = (value.strip() for value in matches[0].groups())
    branch = None if branch_raw == "Pending" else branch_raw
    pr = None if pr_raw == "Pending" else pr_raw
    state_end = next(
        (heading.start() for heading in headings[state_index + 1 :]),
        len(phase_body),
    )
    state_content = phase_body[state_headings[0].end() : state_end].strip()
    expected_content = re.compile(
        rf"\*\*Branch:\*\* {re.escape(branch_raw)}\n\s*"
        rf"\*\*Draft pull request:\*\* {re.escape(pr_raw)}"
    )
    if expected_content.fullmatch(state_content) is None:
        raise PlanSetError(
            f"phase {key} in {path} has invalid Implementation State content"
        )
    if branch is not None and (
        branch.lower() in INVALID_BRANCH_TEXT or not _valid_branch_name(branch)
    ):
        raise PlanSetError(f"phase {key} in {path} has an invalid branch name")
    if pr is not None and branch is None:
        raise PlanSetError(f"phase {key} in {path} has a pull request without a branch")
    if pr is not None and not valid_github_pr_url(pr):
        raise PlanSetError(
            f"phase {key} in {path} has an invalid draft pull request URL"
        )
    return ImplementationState(branch, pr)


def _parse_phase_contract(phase_body: str, key: str, path: Path) -> bool:
    section_names = re.findall(r"^### (.+?)\s*$", phase_body, re.MULTILINE)
    for required in ("Pull Request Description", "Automated Testing", "Done When"):
        if section_names.count(required) != 1:
            raise PlanSetError(
                f"phase {key} in {path} must contain exactly one {required} section"
            )
    if sum(section_names.count(name) for name in ("TDD Cycles", "Steps")) != 1:
        raise PlanSetError(
            f"phase {key} in {path} must contain exactly one of TDD Cycles or Steps"
        )
    if _section(phase_body, "Pull Request Description") is None:
        raise PlanSetError(f"phase {key} in {path} is missing Pull Request Description")
    work = [(name, _section(phase_body, name)) for name in ("TDD Cycles", "Steps")]
    work = [(name, section) for name, section in work if section is not None]
    if len(work) != 1:
        raise PlanSetError(
            f"phase {key} in {path} must contain exactly one of TDD Cycles or Steps"
        )
    heading, work_body = work[0]
    assert work_body is not None
    item = "Cycle" if heading == "TDD Cycles" else "Step"
    items = list(re.finditer(rf"^#### {item} \d+:\s*.+$", work_body, re.MULTILINE))
    if not items:
        raise PlanSetError(f"phase {key} in {path} has no {item.lower()} entries")
    states = []
    for index, match in enumerate(items):
        end = items[index + 1].start() if index + 1 < len(items) else len(work_body)
        item_states = re.findall(
            r"^- \[([ x])\] Complete\s*$", work_body[match.end() : end], re.MULTILINE
        )
        if not item_states:
            raise PlanSetError(
                f"phase {key} in {path} has a {item.lower()} without Complete state"
            )
        states.extend(item_states)
    automated = _section(phase_body, "Automated Testing")
    done = _section(phase_body, "Done When")
    if (
        automated is None
        or re.search(r"^\*\*Run:\*\*\s*\S", automated, re.MULTILINE) is None
    ):
        raise PlanSetError(f"phase {key} in {path} is missing Automated Testing Run")
    if done is None:
        raise PlanSetError(f"phase {key} in {path} is missing Done When")
    automated_states = CHECKBOX_RE.findall(automated)
    done_states = CHECKBOX_RE.findall(done)
    if not done_states:
        raise PlanSetError(f"phase {key} in {path} has missing required checkboxes")
    states.extend(automated_states + done_states)
    return all(state == "x" for state in states)


def load_plan_member(path: Path, source_issue: str) -> PlanMember:
    match = re.fullmatch(
        PLAN_RE_TEMPLATE.format(issue=re.escape(source_issue)), path.name
    )
    if match is None:
        raise PlanSetError(f"invalid canonical plan filename: {path.name}")
    frontmatter, body = _frontmatter_and_body(path)
    frontmatter_repo = _frontmatter_repository(frontmatter, path)
    repositories = REPOSITORY_RE.findall(body)
    repository_fields = re.findall(r"^\*\*Repository:\*\*", body, re.MULTILINE)
    if len(repositories) != 1 or len(repository_fields) != 1:
        raise PlanSetError(f"plan {path} must contain exactly one Repository field")
    repository = repositories[0]
    if repository != frontmatter_repo:
        raise PlanSetError(
            f"plan {path} frontmatter repository {frontmatter_repo!r} does not match body {repository!r}"
        )
    dependencies = _dependency_rows(body, path)
    phase_matches = list(PHASE_RE.finditer(body))
    raw_phase_matches = list(RAW_PHASE_RE.finditer(body))
    if not raw_phase_matches:
        raise PlanSetError(f"plan {path} has no Phase sections")
    if len(phase_matches) != len(raw_phase_matches):
        invalid = next(
            heading.group(0)
            for heading in raw_phase_matches
            if PHASE_RE.fullmatch(heading.group(0)) is None
        )
        raise PlanSetError(f"plan {path} has invalid Phase heading: {invalid}")
    phases = []
    for index, phase_match in enumerate(phase_matches):
        end = (
            phase_matches[index + 1].start()
            if index + 1 < len(phase_matches)
            else len(body)
        )
        phase_body = body[phase_match.end() : end]
        key = phase_match.group(2).upper()
        title = phase_match.group(3).strip()
        if not title:
            raise PlanSetError(f"phase {key} in {path} has an empty title")
        if key not in dependencies:
            raise PlanSetError(f"phase {key} in {path} has no dependency row")
        state = _parse_state(phase_body, key, path)
        complete = _parse_phase_contract(phase_body, key, path)
        if complete and state.branch is None:
            raise PlanSetError(
                f"phase {key} in {path} is complete but has pending implementation state"
            )
        phases.append(
            PlanPhase(
                key,
                int(phase_match.group(1)),
                title,
                repository,
                dependencies[key],
                complete,
                state,
                path,
            )
        )
    extra = set(dependencies) - {phase.key for phase in phases}
    if extra:
        raise PlanSetError(
            f"plan {path} has dependency rows without phases: {', '.join(sorted(extra))}"
        )
    return PlanMember(path, match.group(1), repository, tuple(phases))


def validate_plan_set(source_issue: str, members: Sequence[PlanMember]) -> PlanSet:
    if not members:
        raise PlanSetError(f"canonical plan artifact not found for {source_issue}")
    qualifiers = [member.qualifier for member in members]
    if len(members) == 1 and qualifiers[0] is not None:
        raise PlanSetError(f"single plan must be unqualified for {source_issue}")
    if len(members) > 1 and any(qualifier is None for qualifier in qualifiers):
        raise PlanSetError(
            f"plan set for {source_issue} mixes unqualified and qualified plans"
        )
    if len({qualifier for qualifier in qualifiers}) != len(qualifiers):
        raise PlanSetError(f"plan set for {source_issue} has duplicate qualifiers")
    phases: dict[str, PlanPhase] = {}
    for member in members:
        for phase in member.phases:
            if phase.key in phases:
                raise PlanSetError(
                    f"duplicate phase key {phase.key} in {phases[phase.key].plan_path} and {phase.plan_path}"
                )
            phases[phase.key] = phase
    for phase in phases.values():
        if phase.dependency == phase.key:
            raise PlanSetError(f"phase {phase.key} depends on itself")
        if phase.dependency is not None and phase.dependency not in phases:
            raise PlanSetError(
                f"phase {phase.key} depends on unknown phase {phase.dependency}"
            )
    for start in phases:
        seen = []
        current: str | None = start
        while current is not None:
            if current in seen:
                cycle = " -> ".join([*seen[seen.index(current) :], current])
                raise PlanSetError(f"dependency cycle: {cycle}")
            seen.append(current)
            current = phases[current].dependency
    return PlanSet(source_issue, tuple(members), phases)


def load_plan_set(issue_key: str, env: Mapping[str, str]) -> PlanSet:
    issue_dir = _issue_dir(issue_key, env)
    pattern = re.compile(PLAN_RE_TEMPLATE.format(issue=re.escape(issue_key)))
    plan_like = sorted(
        path
        for path in issue_dir.iterdir()
        if path.is_file()
        and path.name.startswith(f"{issue_key}-plan")
        and path.suffix == ".md"
    )
    invalid = [path.name for path in plan_like if pattern.fullmatch(path.name) is None]
    if invalid:
        raise PlanSetError(f"invalid canonical plan filename: {invalid[0]}")
    paths = plan_like
    if not paths:
        raise PlanSetError(f"canonical plan artifact not found for {issue_key}")
    qualifiers = [pattern.fullmatch(path.name).group(1) for path in paths]  # type: ignore[union-attr]
    if len(paths) == 1 and qualifiers[0] is not None:
        raise PlanSetError(f"single plan must be unqualified for {issue_key}")
    if any(item is None for item in qualifiers) and len(paths) > 1:
        raise PlanSetError(
            f"plan set for {issue_key} mixes unqualified and qualified plans"
        )
    return validate_plan_set(
        issue_key, [load_plan_member(path, issue_key) for path in paths]
    )


def phase_status(phase: PlanPhase) -> PhaseStatus:
    if phase.state.branch is None:
        return PhaseStatus.NOT_STARTED
    if phase.state.draft_pull_request is None:
        return PhaseStatus.IN_PROGRESS
    if phase.required_checkboxes_complete:
        return PhaseStatus.DEPENDENCY_COMPLETE
    return PhaseStatus.LAUNCHED


def select_phase(
    plan_set: PlanSet, requested_phase: str | None, current_repository: str | None
) -> PlanPhase:
    unfinished = [
        phase
        for phase in plan_set.phases.values()
        if phase_status(phase) in {PhaseStatus.IN_PROGRESS, PhaseStatus.LAUNCHED}
    ]
    if unfinished:
        details = ", ".join(
            sorted(
                f"{phase.key} on branch {phase.state.branch}" for phase in unfinished
            )
        )
        raise PlanSetError(f"preserved unfinished work: {details}")
    incomplete = [
        phase
        for phase in plan_set.phases.values()
        if phase_status(phase) is not PhaseStatus.DEPENDENCY_COMPLETE
    ]
    if not incomplete:
        raise PlanSetError("plan set is complete")
    ready = [
        phase
        for phase in incomplete
        if phase_status(phase) is PhaseStatus.NOT_STARTED
        and (
            phase.dependency is None
            or phase_status(plan_set.phases[phase.dependency])
            is PhaseStatus.DEPENDENCY_COMPLETE
        )
    ]
    if requested_phase is not None:
        key = requested_phase.upper()
        phase = plan_set.phases.get(key)
        if phase is None:
            raise PlanSetError(f"unknown phase {key}")
        if phase not in ready:
            raise PlanSetError(f"phase {key} is not eligible")
        if current_repository is not None and phase.repository != current_repository:
            raise PlanSetError(f"phase {key} requires repository {phase.repository}")
        return phase
    if len(ready) > 1:
        raise PlanSetError(
            "several eligible phases: "
            + ", ".join(
                sorted(
                    f"{phase.key} ({phase.repository}, {phase.plan_path.name}, {phase.title})"
                    for phase in ready
                )
            )
        )
    if len(ready) == 1:
        phase = ready[0]
        if current_repository is not None and phase.repository != current_repository:
            raise PlanSetError(
                f"phase {phase.key} requires repository {phase.repository}"
            )
        return phase
    blockers = ", ".join(
        sorted(f"{phase.key} waits for {phase.dependency}" for phase in incomplete)
    )
    raise PlanSetError(f"all incomplete phases are blocked: {blockers}")


def update_implementation_state(
    plan_path: Path,
    phase_key: str,
    *,
    branch: str | None = None,
    draft_pull_request: str | None = None,
) -> None:
    if (branch is None) == (draft_pull_request is None):
        raise PlanSetError("supply exactly one implementation-state update")
    raw_text = plan_path.read_bytes().decode("utf-8")
    normalized = []
    offsets = []
    index = 0
    while index < len(raw_text):
        offsets.append(index)
        if raw_text.startswith("\r\n", index):
            normalized.append("\n")
            index += 2
        else:
            normalized.append(raw_text[index])
            index += 1
    offsets.append(len(raw_text))
    text = "".join(normalized)
    matches = list(PHASE_RE.finditer(text))
    target = next(
        (
            index
            for index, match in enumerate(matches)
            if match.group(2).upper() == phase_key.upper()
        ),
        None,
    )
    if target is None:
        raise PlanSetError(f"phase {phase_key} not found in {plan_path}")
    start = matches[target].end()
    end = matches[target + 1].start() if target + 1 < len(matches) else len(text)
    phase_body = text[start:end]
    state_matches = list(STATE_RE.finditer(phase_body))
    if len(state_matches) != 1:
        raise PlanSetError(
            f"phase {phase_key} must contain exactly one Implementation State"
        )
    _parse_state(phase_body, phase_key.upper(), plan_path)
    state = state_matches[0]
    if branch is not None and (
        branch.lower() in INVALID_BRANCH_TEXT or not _valid_branch_name(branch)
    ):
        raise PlanSetError(f"invalid implementation branch: {branch}")
    if draft_pull_request is not None:
        if not valid_github_pr_url(draft_pull_request):
            raise PlanSetError(f"invalid draft pull request URL: {draft_pull_request}")
        if state.group(1).strip() == "Pending":
            raise PlanSetError(
                f"phase {phase_key} cannot record a pull request while Branch is Pending"
            )
    field_index = 0 if branch is not None else 1
    new_value = branch if branch is not None else draft_pull_request
    assert new_value is not None
    current = state.group(field_index + 1).strip()
    if current not in {"Pending", new_value}:
        raise PlanSetError(
            f"phase {phase_key} already contains a different value: {current}"
        )
    if current == new_value:
        return
    field_start, field_end = state.span(field_index + 1)
    absolute_start = start + field_start
    absolute_end = start + field_end
    raw_start = offsets[absolute_start]
    raw_end = offsets[absolute_end]
    updated = raw_text[:raw_start] + new_value + raw_text[raw_end:]
    temporary = plan_path.with_name(f".{plan_path.name}.tmp-{os.getpid()}")
    try:
        temporary.write_bytes(updated.encode("utf-8"))
        os.chmod(temporary, plan_path.stat().st_mode)
        temporary.replace(plan_path)
    finally:
        temporary.unlink(missing_ok=True)
