"""Tests for PSC plan-set parsing, selection, and state updates."""

from pathlib import Path

import pytest

import psc_plan_set as plans


def body(
    repo="acme/api",
    key="API-101",
    dependency="—",
    cycle=" ",
    branch="Pending",
    pr="Pending",
):
    return f"""# Plan

**Repository:** {repo}

## Phase Dependencies

| Phase issue | Depends On |
|---|---|
| {key} | {dependency} |

## Phase 1: {key} Build it

### Pull Request Description

Build it.

### Overview

One phase.

### Implementation State

**Branch:** {branch}

**Draft pull request:** {pr}

### TDD Cycles

#### Cycle 1: Works

- [{cycle}] Complete

### Automated Testing

- [{cycle}] Tests pass

**Run:** `pytest`

### Done When

- [{cycle}] Done
"""


def artifact(path: Path, content: str, repo="acme/api"):
    path.write_text(f"""---
Repositories:
  - {repo}
Created: "[[2026-12-07]]"
---
{content}""")
    return path


def test_loads_one_unqualified_plan(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body())

    result = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    assert len(result.members) == 1
    assert result.members[0].repository == "acme/api"
    assert result.phases["API-101"].dependency is None
    assert plans.phase_status(result.phases["API-101"]) is plans.PhaseStatus.NOT_STARTED


def test_loads_qualified_cross_repository_plan_set(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan-backend.md", body(), "acme/api")
    artifact(
        issue_dir / "API-1-plan-frontend.md",
        body("acme/web", "WEB-202", "API-101"),
        "acme/web",
    )

    result = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    assert [member.qualifier for member in result.members] == ["backend", "frontend"]
    assert result.phases["WEB-202"].dependency == "API-101"


def test_rejects_noncanonical_plan_member_name(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan-Frontend.md", body())

    with pytest.raises(plans.PlanSetError, match="invalid canonical plan filename"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_single_qualified_plan(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan-api.md", body())

    with pytest.raises(plans.PlanSetError, match="single plan must be unqualified"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_mixed_unqualified_and_qualified_plans(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body())
    artifact(issue_dir / "API-1-plan-web.md", body("acme/web", "WEB-202"), "acme/web")

    with pytest.raises(plans.PlanSetError, match="mixes unqualified and qualified"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_complete_phase_with_pending_operational_state(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body(cycle="x"))

    with pytest.raises(plans.PlanSetError, match="complete but has pending"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_unkeyed_or_punctuated_phase_headings(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(
        issue_dir / "API-1-plan.md",
        body() + "\n## Phase 2: Missing key\n\n### Pull Request Description\n\nNope.\n",
    )
    with pytest.raises(plans.PlanSetError, match="invalid Phase heading"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    artifact(
        issue_dir / "API-1-plan.md",
        body().replace("## Phase 1: API-101 Build it", "## Phase 1: API-101: Build it"),
    )
    with pytest.raises(plans.PlanSetError, match="invalid Phase heading"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    artifact(
        issue_dir / "API-1-plan.md",
        body().replace("## Phase 1: API-101 Build it", "## Phase 1:\nAPI-101 Build it"),
    )
    with pytest.raises(plans.PlanSetError, match="invalid Phase heading"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_github_repository_rejects_spoofed_hosts():
    assert plans.github_repository("git@github.com:acme/api.git") == "acme/api"
    assert plans.github_repository("https://github.com/acme/api.git") == "acme/api"
    assert plans.github_repository("https://example.test/github.com/acme/api") is None


def test_rejects_legacy_plan_and_repository_mismatch(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(
        issue_dir / "API-1-plan.md", body().replace("**Repository:** acme/api\n", "")
    )
    with pytest.raises(plans.PlanSetError, match="Repository"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    artifact(issue_dir / "API-1-plan.md", body(), "acme/other")
    with pytest.raises(plans.PlanSetError, match="frontmatter.*body"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_malformed_dependency_separator(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body().replace("|---|---|", "| nope | --- |"))

    with pytest.raises(plans.PlanSetError, match="dependency table separator"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


@pytest.mark.parametrize("dependency", ["—", "None", "none", ""])
def test_accepts_each_no_dependency_marker(tmp_path, dependency):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body(dependency=dependency))

    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    assert plan_set.phases["API-101"].dependency is None


def test_rejects_missing_dependency_duplicate_key_and_cycle(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body(dependency="MISSING-1"))
    with pytest.raises(plans.PlanSetError, match="unknown phase"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    (issue_dir / "API-1-plan.md").unlink()
    artifact(issue_dir / "API-1-plan-a.md", body(dependency="WEB-202"))
    artifact(issue_dir / "API-1-plan-b.md", body("acme/api", "WEB-202", "API-101"))
    with pytest.raises(plans.PlanSetError, match="cycle"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_selects_only_ready_not_started_phase_in_current_repository(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(
        issue_dir / "API-1-plan-a.md",
        body(
            cycle="x",
            branch="feature/API-101-work",
            pr="https://github.com/acme/api/pull/1",
        ),
    )
    artifact(
        issue_dir / "API-1-plan-b.md",
        body("acme/web", "WEB-202", "API-101"),
        "acme/web",
    )
    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    selected = plans.select_phase(plan_set, None, "acme/web")

    assert selected.key == "WEB-202"


def test_selects_ready_phase_without_repository_context(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan.md", body(key="API-101"))
    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    selected = plans.select_phase(plan_set, None, None)

    assert selected.key == "API-101"


def test_selection_requires_phase_when_ready_phases_span_repositories(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan-api.md", body(key="API-101"))
    artifact(issue_dir / "API-1-plan-web.md", body("acme/web", "WEB-202"), "acme/web")
    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    with pytest.raises(plans.PlanSetError, match="several eligible.*API-101.*WEB-202"):
        plans.select_phase(plan_set, None, "acme/api")


def test_rejects_invalid_branch_names_and_extra_state_content(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    for invalid in ("HEAD", "foo/.bar", "foo.lock/bar"):
        artifact(issue_dir / "API-1-plan.md", body(branch=invalid))
        with pytest.raises(plans.PlanSetError, match="invalid branch name"):
            plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    extra = body().replace(
        "**Draft pull request:** Pending\n\n### TDD Cycles",
        "**Draft pull request:** Pending\n\nUnexpected\n\n### TDD Cycles",
    )
    artifact(issue_dir / "API-1-plan.md", extra)
    with pytest.raises(
        plans.PlanSetError, match="invalid Implementation State content"
    ):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_duplicate_required_sections(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    duplicate = body().replace(
        "### Done When",
        "### Automated Testing\n\n- [ ] Duplicate\n\n**Run:** `pytest`\n\n### Done When",
    )
    artifact(issue_dir / "API-1-plan.md", duplicate)

    with pytest.raises(plans.PlanSetError, match="exactly one Automated Testing"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_work_section_before_implementation_state(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    phase = body()
    overview = "### Overview\n\nOne phase.\n\n"
    state = "### Implementation State\n\n**Branch:** Pending\n\n**Draft pull request:** Pending\n\n"
    misplaced = phase.replace(overview + state, "").replace(
        "### TDD Cycles", "### TDD Cycles\n\n" + overview + state, 1
    )
    artifact(issue_dir / "API-1-plan.md", misplaced)

    with pytest.raises(plans.PlanSetError, match="immediately after Overview"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_rejects_duplicate_or_misplaced_implementation_state(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    duplicate = body().replace(
        "### TDD Cycles",
        "### Implementation State\n\n**Branch:** Pending\n\n**Draft pull request:** Pending\n\n### TDD Cycles",
    )
    artifact(issue_dir / "API-1-plan.md", duplicate)
    with pytest.raises(plans.PlanSetError, match="exactly one Implementation State"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    misplaced = (
        body()
        .replace("### Overview\n\nOne phase.\n\n", "")
        .replace("### TDD Cycles", "### Overview\n\nOne phase.\n\n### TDD Cycles")
    )
    artifact(issue_dir / "API-1-plan.md", misplaced)
    with pytest.raises(plans.PlanSetError, match="immediately after Overview"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_selection_reports_ambiguity_blockers_and_preserved_work(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(issue_dir / "API-1-plan-a.md", body(key="API-101"))
    artifact(issue_dir / "API-1-plan-b.md", body(key="API-102"))
    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})
    with pytest.raises(plans.PlanSetError, match="several eligible"):
        plans.select_phase(plan_set, None, "acme/api")

    (issue_dir / "API-1-plan-a.md").unlink()
    (issue_dir / "API-1-plan-b.md").unlink()
    artifact(
        issue_dir / "API-1-plan.md", body(key="API-101", branch="feature/API-101-work")
    )
    plan_set = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})
    with pytest.raises(plans.PlanSetError, match="preserved unfinished"):
        plans.select_phase(plan_set, None, "acme/api")


def test_accepts_automated_testing_without_checkbox(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    without_checkbox = body().replace("- [ ] Tests pass\n\n", "")
    artifact(issue_dir / "API-1-plan.md", without_checkbox)

    result = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})

    assert plans.phase_status(result.phases["API-101"]) is plans.PhaseStatus.NOT_STARTED


def test_updates_only_pending_implementation_state_atomically(tmp_path):
    path = artifact(tmp_path / "API-1-plan.md", body())

    plans.update_implementation_state(path, "API-101", branch="feature/API-101-work")
    plans.update_implementation_state(
        path, "API-101", draft_pull_request="https://github.com/acme/api/pull/1"
    )

    text = path.read_text()
    assert "**Branch:** feature/API-101-work" in text
    assert "**Draft pull request:** https://github.com/acme/api/pull/1" in text
    with pytest.raises(plans.PlanSetError, match="already contains"):
        plans.update_implementation_state(
            path, "API-101", branch="feature/API-101-other"
        )


def test_accepts_and_updates_state_fields_on_adjacent_lines(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    adjacent = body().replace(
        "**Branch:** Pending\n\n**Draft pull request:**",
        "**Branch:** Pending\n**Draft pull request:**",
    )
    assert adjacent != body()
    path = artifact(issue_dir / "API-1-plan.md", adjacent)

    result = plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})
    assert plans.phase_status(result.phases["API-101"]) is plans.PhaseStatus.NOT_STARTED

    plans.update_implementation_state(path, "API-101", branch="feature/API-101-work")
    plans.update_implementation_state(
        path, "API-101", draft_pull_request="https://github.com/acme/api/pull/1"
    )
    assert (
        "**Branch:** feature/API-101-work\n"
        "**Draft pull request:** https://github.com/acme/api/pull/1"
    ) in path.read_text()


def test_state_update_preserves_crlf_bytes(tmp_path):
    path = artifact(tmp_path / "API-1-plan.md", body())
    original = path.read_bytes().replace(b"\n", b"\r\n")
    path.write_bytes(original)

    plans.update_implementation_state(path, "API-101", branch="feature/API-101-work")

    expected = original.replace(
        b"**Branch:** Pending", b"**Branch:** feature/API-101-work", 1
    )
    assert path.read_bytes() == expected


def test_rejects_pull_request_url_with_whitespace(tmp_path):
    issue_dir = tmp_path / "API-1-work"
    issue_dir.mkdir()
    artifact(
        issue_dir / "API-1-plan.md",
        body(branch="feature/API-101-work", pr="https://github.com/acme /api/pull/1"),
    )

    with pytest.raises(plans.PlanSetError, match="invalid draft pull request URL"):
        plans.load_plan_set("API-1", {"CLAUDE_DOCS_ROOT": str(tmp_path)})


def test_state_update_rejects_invalid_values_and_pr_without_branch(tmp_path):
    path = artifact(tmp_path / "API-1-plan.md", body())

    with pytest.raises(plans.PlanSetError, match="invalid implementation branch"):
        plans.update_implementation_state(path, "API-101", branch="foo/.bar")
    with pytest.raises(plans.PlanSetError, match="invalid draft pull request URL"):
        plans.update_implementation_state(
            path, "API-101", draft_pull_request="not-a-url"
        )
    with pytest.raises(plans.PlanSetError, match="while Branch is Pending"):
        plans.update_implementation_state(
            path,
            "API-101",
            draft_pull_request="https://github.com/acme/api/pull/1",
        )
