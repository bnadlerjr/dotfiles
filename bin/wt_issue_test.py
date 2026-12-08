"""Tests for the tracker-neutral wt issue subcommand."""

import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

CLI = Path(__file__).parent / "wt-issue"
_spec = importlib.util.spec_from_file_location(
    "wt_issue", CLI, loader=SourceFileLoader("wt_issue", str(CLI))
)
wt_issue = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = wt_issue
_spec.loader.exec_module(wt_issue)


def test_parses_tracker_harness_base_issue_and_plan(tmp_path):
    plan = tmp_path / "API-1-plan.md"
    options = wt_issue.parse_args(
        [
            "--tracker",
            "linear",
            "--harness",
            "pi",
            "--base",
            "main",
            "API-101",
            str(plan),
        ]
    )

    assert (options.tracker, options.harness, options.base, options.issue, options.plan_file) == (
        "linear",
        "pi",
        "main",
        "API-101",
        plan,
    )


def test_fetches_jira_and_linear_titles_and_verifies_keys(monkeypatch):
    def fake_run(command, **kwargs):
        if command[0] == "jira":
            payload = {"key": "API-101", "fields": {"summary": "Build API"}}
        else:
            payload = {"identifier": "WEB-202", "title": "Build Web"}
        return wt_issue.subprocess.CompletedProcess(command, 0, json.dumps(payload), "")

    monkeypatch.setattr(wt_issue.subprocess, "run", fake_run)

    assert wt_issue.fetch_issue_title("jira", "API-101") == "Build API"
    assert wt_issue.fetch_issue_title("linear", "WEB-202") == "Build Web"


def test_branch_name_uses_existing_convention():
    assert wt_issue.feature_branch("API-101", "Build the API!") == "feature/API-101-build-the-api"


def test_successful_run_creates_registers_launches_and_records_state(monkeypatch, tmp_path):
    plan = tmp_path / "API-1-plan.md"
    plan.write_text("plan")
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    calls = []

    monkeypatch.setattr(wt_issue, "preflight", lambda launch, cwd: calls.append(("preflight", cwd)))
    monkeypatch.setattr(wt_issue, "fetch_issue_title", lambda tracker, key: "Build API")
    monkeypatch.setattr(wt_issue, "create_worktree", lambda branch, base, cwd: worktree)
    monkeypatch.setattr(
        wt_issue,
        "update_implementation_state",
        lambda path, key, **state: calls.append(("state", key, state)),
    )
    monkeypatch.setattr(
        wt_issue, "register_with_machete", lambda branch, base, path: calls.append(("machete", branch, base, path))
    )
    monkeypatch.setattr(
        wt_issue,
        "run_harness",
        lambda harness, path, issue, cwd: calls.append(
            ("harness", harness, path, issue, cwd)
        )
        or 0,
    )
    monkeypatch.setattr(
        wt_issue,
        "find_pull_request",
        lambda branch, cwd: "https://github.com/acme/api/pull/1",
    )

    result = wt_issue.run(
        wt_issue.IssueLaunch("jira", "claude", "main", "API-101", plan),
        tmp_path,
    )

    assert result == 0
    assert calls == [
        ("preflight", tmp_path),
        ("state", "API-101", {"branch": "feature/API-101-build-api"}),
        ("machete", "feature/API-101-build-api", "main", worktree),
        ("harness", "claude", plan.resolve(), "API-101", worktree),
        (
            "state",
            "API-101",
            {"draft_pull_request": "https://github.com/acme/api/pull/1"},
        ),
    ]


def test_harness_failure_preserves_state_and_skips_pr_lookup(monkeypatch, tmp_path):
    plan = tmp_path / "API-1-plan.md"
    plan.write_text("plan")
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    looked_up = []

    monkeypatch.setattr(wt_issue, "preflight", lambda launch, cwd: None)
    monkeypatch.setattr(wt_issue, "fetch_issue_title", lambda tracker, key: "Build API")
    monkeypatch.setattr(wt_issue, "create_worktree", lambda branch, base, cwd: worktree)
    monkeypatch.setattr(wt_issue, "update_implementation_state", lambda *args, **kwargs: None)
    monkeypatch.setattr(wt_issue, "register_with_machete", lambda *args: None)
    monkeypatch.setattr(wt_issue, "run_harness", lambda *args: 9)
    monkeypatch.setattr(wt_issue, "find_pull_request", lambda *args: looked_up.append(True))

    with pytest.raises(wt_issue.IssueError, match="harness exited with status 9"):
        wt_issue.run(wt_issue.IssueLaunch("jira", "claude", "main", "API-101", plan), tmp_path)

    assert looked_up == []


def test_pr_lookup_rejects_more_than_one_pull_request(monkeypatch, tmp_path):
    monkeypatch.setattr(
        wt_issue,
        "_run_json",
        lambda command, cwd: [
            {"url": "https://github.com/acme/api/pull/1", "isDraft": True},
            {"url": "https://github.com/acme/api/pull/2", "isDraft": False},
        ],
    )

    with pytest.raises(wt_issue.IssueError, match="exactly one pull request"):
        wt_issue.find_pull_request("feature/API-101-work", tmp_path)


def test_pr_lookup_accepts_a_pull_request_marked_ready(monkeypatch, tmp_path):
    monkeypatch.setattr(
        wt_issue,
        "_run_json",
        lambda command, cwd: [
            {"url": "https://github.com/acme/api/pull/1", "isDraft": False}
        ],
    )

    assert (
        wt_issue.find_pull_request("feature/API-101-work", tmp_path)
        == "https://github.com/acme/api/pull/1"
    )


def test_pr_lookup_rejects_non_github_url(monkeypatch, tmp_path):
    monkeypatch.setattr(
        wt_issue,
        "_run_json",
        lambda command, cwd: [
            {"url": "https://example.test/acme/api/pull/1", "isDraft": True}
        ],
    )

    with pytest.raises(wt_issue.IssueError, match="exactly one pull request"):
        wt_issue.find_pull_request("feature/API-101-work", tmp_path)


def test_preflight_requires_git_machete(monkeypatch, tmp_path):
    launch = wt_issue.IssueLaunch(
        "jira", "claude", "main", "API-101", tmp_path / "API-1-plan.md"
    )
    monkeypatch.setattr(
        wt_issue.shutil,
        "which",
        lambda command: None if command == "git-machete" else f"/bin/{command}",
    )

    with pytest.raises(wt_issue.IssueError, match="git-machete"):
        wt_issue.preflight(launch, tmp_path)


def test_preflight_rejects_unmanaged_base_before_plan_loading(monkeypatch, tmp_path):
    plan = tmp_path / "API-1-plan.md"
    plan.write_text("plan")
    launch = wt_issue.IssueLaunch("jira", "claude", "main", "API-101", plan.resolve())
    monkeypatch.setattr(wt_issue.shutil, "which", lambda command: f"/bin/{command}")
    monkeypatch.setattr(wt_issue, "_git_output", lambda args, cwd: "")

    def fake_run(command, **kwargs):
        status = 1 if command[:3] == ["git", "machete", "is-managed"] else 0
        return wt_issue.subprocess.CompletedProcess(command, status)

    monkeypatch.setattr(wt_issue.subprocess, "run", fake_run)

    with pytest.raises(wt_issue.IssueError, match="not managed by git-machete"):
        wt_issue.preflight(launch, tmp_path)


def test_harness_commands_do_not_run_audit_tests(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(
        wt_issue.subprocess,
        "run",
        lambda command, **kwargs: calls.append((command, kwargs))
        or wt_issue.subprocess.CompletedProcess(command, 0),
    )

    assert (
        wt_issue.run_harness("claude", tmp_path / "plan.md", "API-101", tmp_path)
        == 0
    )
    assert wt_issue.run_harness("pi", tmp_path / "plan.md", "API-101", tmp_path) == 0
    assert calls[0][0][:3] == ["claude", "--permission-mode", "auto"]
    assert calls[1][0][0] == "pi"
    assert all("--phase API-101" in command[-1] for command, _ in calls)
    assert all("audit-tests" not in " ".join(command) for command, _ in calls)


def test_create_worktree_streams_worktrunk_stderr_and_parses_json(monkeypatch, tmp_path):
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if command[:2] == ["git", "show-ref"]:
            return wt_issue.subprocess.CompletedProcess(command, 1)
        if command[0] == "wt":
            return wt_issue.subprocess.CompletedProcess(
                command, 0, json.dumps({"path": str(worktree)}), None
            )
        return wt_issue.subprocess.CompletedProcess(command, 0, "feature/API-101-x\n", "")

    monkeypatch.setattr(wt_issue.subprocess, "run", fake_run)

    assert wt_issue.create_worktree("feature/API-101-x", "main", tmp_path) == worktree
    wt_kwargs = next(kwargs for command, kwargs in calls if command[0] == "wt")
    assert wt_kwargs["stdout"] is wt_issue.subprocess.PIPE
    assert "stderr" not in wt_kwargs and "capture_output" not in wt_kwargs


def test_create_worktree_failure_reports_status_when_stderr_was_streamed(monkeypatch, tmp_path):
    def fake_run(command, **kwargs):
        if command[:2] == ["git", "show-ref"]:
            return wt_issue.subprocess.CompletedProcess(command, 1)
        return wt_issue.subprocess.CompletedProcess(command, 3, "", None)

    monkeypatch.setattr(wt_issue.subprocess, "run", fake_run)

    with pytest.raises(wt_issue.IssueError, match="wt switch --create failed: status 3"):
        wt_issue.create_worktree("feature/API-101-x", "main", tmp_path)


def test_run_announces_each_step_on_stderr(monkeypatch, tmp_path, capsys):
    plan = tmp_path / "API-1-plan.md"
    plan.write_text("plan")
    worktree = tmp_path / "worktree"
    worktree.mkdir()

    monkeypatch.setattr(wt_issue, "preflight", lambda launch, cwd: None)
    monkeypatch.setattr(wt_issue, "fetch_issue_title", lambda tracker, key: "Build API")
    monkeypatch.setattr(wt_issue, "create_worktree", lambda branch, base, cwd: worktree)
    monkeypatch.setattr(wt_issue, "update_implementation_state", lambda *args, **kwargs: None)
    monkeypatch.setattr(wt_issue, "register_with_machete", lambda *args: None)
    monkeypatch.setattr(wt_issue, "run_harness", lambda *args: 0)
    monkeypatch.setattr(
        wt_issue, "find_pull_request", lambda *args: "https://github.com/acme/api/pull/1"
    )

    wt_issue.run(wt_issue.IssueLaunch("jira", "claude", "main", "API-101", plan), tmp_path)

    captured = capsys.readouterr()
    assert captured.out == "https://github.com/acme/api/pull/1\n"
    assert captured.err.splitlines() == [
        "wt issue: fetching API-101 title from jira",
        (
            "wt issue: creating worktree feature/API-101-build-api from main "
            "(pre-start hooks can take several minutes)"
        ),
        "wt issue: registering feature/API-101-build-api with git-machete",
        "wt issue: launching claude for API-101",
        "wt issue: looking up the pull request for feature/API-101-build-api",
    ]
