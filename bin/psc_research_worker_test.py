"""Tests for the isolated PSC research worker launcher.

Run with: uv run --with pytest pytest bin/psc_research_worker_test.py
"""

import importlib.util
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

WORKER = Path(__file__).parent / "psc-research-worker"


def load_worker():
    assert WORKER.exists(), "psc-research-worker has not been implemented"
    spec = importlib.util.spec_from_file_location(
        "psc_research_worker",
        WORKER,
        loader=SourceFileLoader("psc_research_worker", str(WORKER)),
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def worker():
    return load_worker()


def test_default_guard_exists_outside_global_extensions(worker):
    guard = worker.repository_guard_path()
    global_extensions = WORKER.parents[1] / "pi" / "extensions"

    assert guard.is_file()
    assert not guard.is_relative_to(global_extensions)


def test_pi_worker_is_ephemeral_repo_only_and_read_only(worker):
    assert worker.worker_command("pi", Path("/trusted/repository-guard.ts")) == [
        "pi",
        "--print",
        "--no-session",
        "--no-context-files",
        "--no-mcp",
        "--no-extensions",
        "--no-skills",
        "--no-prompt-templates",
        "--no-themes",
        "--no-approve",
        "--extension",
        "/trusted/repository-guard.ts",
        "--offline",
        "--tools",
        "read,grep,find,ls",
    ]


def test_claude_worker_is_ephemeral_repo_only_and_read_only(worker):
    assert worker.worker_command("claude") == [
        "claude",
        "--print",
        "--no-session-persistence",
        "--safe-mode",
        "--disable-slash-commands",
        "--restricted",
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        "Read,Glob,Grep,Task",
    ]


def test_worker_inlines_the_trusted_contract_and_preserves_exit_status(
    worker, monkeypatch, tmp_path
):
    questions = tmp_path / "questions.md"
    questions.write_text("1. Data flow\nDocument the flow.")
    command = tmp_path / "explore-codebase.md"
    command.write_text("Trusted contract\n\n## Research Questions\n$ARGUMENTS\n")
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 7)

    monkeypatch.setattr(worker.subprocess, "run", fake_run)

    assert worker.run("pi", questions, command) == 7
    assert calls[0][0] == worker.worker_command("pi", worker.repository_guard_path())
    assert calls[0][1] == {
        "input": (
            "Trusted contract\n\n## Research Questions\n"
            "1. Data flow\nDocument the flow.\n"
        ),
        "text": True,
        "check": False,
    }


def test_worker_rejects_unknown_harness(worker):
    with pytest.raises(ValueError, match="unsupported harness"):
        worker.worker_command("other")
