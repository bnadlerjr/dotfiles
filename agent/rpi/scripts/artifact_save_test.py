import os
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("artifact-save")


class ArtifactSaveTest(unittest.TestCase):
    def run_script(
        self,
        *args: str,
        cwd: Path,
        env: dict[str, str],
        body: str = "",
    ) -> subprocess.CompletedProcess[str]:
        self.assertTrue(SCRIPT.exists(), "artifact-save script does not exist")
        return subprocess.run(
            [SCRIPT, *args],
            cwd=cwd,
            env=env,
            input=body,
            capture_output=True,
            text=True,
        )

    def test_help_documents_all_arguments(self) -> None:
        self.assertTrue(SCRIPT.exists(), "artifact-save script does not exist")
        result = subprocess.run(
            [SCRIPT, "-h"], capture_output=True, text=True, env=os.environ.copy()
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Artifact directory", result.stdout)
        self.assertIn("Artifact type in kebab-case", result.stdout)
        self.assertIn("--qualifier", result.stdout)
        self.assertIn("--tracker {jira,linear}", result.stdout)
        self.assertNotIn("--project", result.stdout)

    def test_saves_a_dated_artifact_using_agent_docs_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "2026-01-15-save-artifacts"
            artifact_dir.mkdir()
            env = os.environ | {"AGENT_DOCS_ROOT": str(root)}

            result = self.run_script(
                artifact_dir,
                "design",
                "--qualifier",
                "draft",
                cwd=repo,
                env=env,
                body="---\nOld: metadata\n---\n# Design\n\nBody\n",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            saved = artifact_dir / "save-artifacts-design-draft.md"
            self.assertEqual(Path(result.stdout.strip()), saved.resolve())
            content = saved.read_text()
            self.assertIn("  - agent-artifact\n", content)
            self.assertNotIn("claude", content.casefold())
            self.assertIn("  - design\n", content)
            self.assertNotIn("Area:", content)
            self.assertNotIn("Project:", content)
            self.assertNotIn("ProjectSlug:", content)
            self.assertIn("Repositories:\n  - owner/repo\n", content)
            self.assertTrue(content.endswith("# Design\n\nBody\n"))
            self.assertNotIn("Old: metadata", content)

    def test_issue_directory_requires_a_tracker(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "POPS-123-save-artifacts"
            artifact_dir.mkdir()
            env = os.environ | {"AGENT_DOCS_ROOT": str(root)}

            result = self.run_script(
                artifact_dir,
                "plan",
                cwd=repo,
                env=env,
                body="# Plan\n",
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--tracker is required for issue directories", result.stderr)

    def test_warns_and_saves_when_jira_lookup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "POPS-123-save-artifacts"
            artifact_dir.mkdir()
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            jira = bin_dir / "jira"
            jira.write_text("#!/bin/sh\nexit 1\n")
            jira.chmod(0o755)
            env = os.environ | {
                "AGENT_DOCS_ROOT": str(root),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
            }

            result = self.run_script(
                artifact_dir,
                "plan",
                "--tracker",
                "jira",
                cwd=repo,
                env=env,
                body="# Plan\n",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(
                "warning: could not read POPS-123 from jira; ParentIssue left out",
                result.stderr,
            )
            content = Path(result.stdout.strip()).read_text()
            self.assertIn("IssueTracker: jira\n", content)
            self.assertIn("Issue: POPS-123\n", content)
            self.assertNotIn("ParentIssue:", content)

    def test_issue_artifact_records_parent_and_preserves_created(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "POPS-123-save-artifacts"
            artifact_dir.mkdir()
            saved = artifact_dir / "POPS-123-plan.md"
            saved.write_text('---\nCreated: "[[2025-12-01]]"\n---\nOld body\n')
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            jira = bin_dir / "jira"
            jira.write_text(
                "#!/bin/sh\nprintf '%s\\n' '{\"fields\":{\"parent\":{\"key\":\"POPS-99\"}}}'\n"
            )
            jira.chmod(0o755)
            env = os.environ | {
                "AGENT_DOCS_ROOT": str(root),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
            }

            result = self.run_script(
                artifact_dir,
                "plan",
                "--tracker",
                "jira",
                cwd=repo,
                env=env,
                body="# New plan\n",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            content = saved.read_text()
            self.assertIn('Created: "[[2025-12-01]]"\n', content)
            self.assertIn("IssueTracker: jira\n", content)
            self.assertIn("Issue: POPS-123\n", content)
            self.assertIn("ParentIssue: POPS-99\n", content)
            self.assertNotIn("Jira", content)
            self.assertTrue(content.endswith("# New plan\n"))
            self.assertIn(f"replaced {saved.resolve()}", result.stderr)

    def test_linear_issue_without_a_parent_does_not_warn(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "ENG-44-build-web"
            artifact_dir.mkdir()
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            linearis = bin_dir / "linearis"
            linearis.write_text("#!/bin/sh\nprintf '%s\\n' '{\"parent\":null}'\n")
            linearis.chmod(0o755)
            env = os.environ | {
                "AGENT_DOCS_ROOT": str(root),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
            }

            result = self.run_script(
                artifact_dir,
                "research",
                "--tracker",
                "linear",
                cwd=repo,
                env=env,
                body="# Research\n",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("warning:", result.stderr)
            self.assertNotIn("ParentIssue:", Path(result.stdout.strip()).read_text())

    def test_linear_issue_records_its_parent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root, repo = self.setup_workspace(temp)
            artifact_dir = root / "ENG-44-build-web"
            artifact_dir.mkdir()
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            linearis = bin_dir / "linearis"
            linearis.write_text(
                "#!/bin/sh\nprintf '%s\\n' '{\"parent\":{\"identifier\":\"ENG-10\"}}'\n"
            )
            linearis.chmod(0o755)
            env = os.environ | {
                "AGENT_DOCS_ROOT": str(root),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
            }

            result = self.run_script(
                artifact_dir,
                "research",
                "--tracker",
                "linear",
                cwd=repo,
                env=env,
                body="# Research\n",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            content = Path(result.stdout.strip()).read_text()
            self.assertIn("IssueTracker: linear\n", content)
            self.assertIn("Issue: ENG-44\n", content)
            self.assertIn("ParentIssue: ENG-10\n", content)
            self.assertNotIn("Jira", content)

    @staticmethod
    def setup_workspace(temp: Path) -> tuple[Path, Path]:
        root = temp / "artifacts"
        root.mkdir()
        repo = temp / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(
            ["git", "remote", "add", "origin", "git@github.com:owner/repo.git"],
            cwd=repo,
            check=True,
        )
        return root, repo


if __name__ == "__main__":
    unittest.main()
