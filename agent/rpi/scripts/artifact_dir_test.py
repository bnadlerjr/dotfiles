import os
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path


SCRIPT = Path(__file__).with_name("artifact-dir")


class ArtifactDirTest(unittest.TestCase):
    def run_script(self, *args: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        self.assertTrue(SCRIPT.exists(), "artifact-dir script does not exist")
        return subprocess.run(
            [SCRIPT, *args],
            capture_output=True,
            text=True,
            env=env,
        )

    def test_describe_uses_agent_docs_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root = temp / "artifacts"
            root.mkdir()
            env = os.environ | {"AGENT_DOCS_ROOT": str(root)}

            result = self.run_script(
                "--describe", "Save approved artifacts to Obsidian", env=env
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            created = Path(result.stdout.strip())
            self.assertEqual(created.parent, root)
            self.assertTrue(
                created.name.endswith("-save-approved-artifacts-to-obsidian")
            )
            self.assertTrue(created.is_dir())

    def test_describe_uses_xdg_data_home_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root = temp / "data" / "agent-artifacts"
            root.mkdir(parents=True)
            env = os.environ.copy()
            env.pop("AGENT_DOCS_ROOT", None)
            env["XDG_DATA_HOME"] = str(temp / "data")

            result = self.run_script("--describe", "Write build plan", env=env)

            self.assertEqual(result.returncode, 0, result.stderr)
            created = Path(result.stdout.strip())
            self.assertEqual(created.parent, root)
            self.assertTrue(created.name.endswith("-write-build-plan"))

    def test_long_slugs_are_capped_at_a_word_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            root = temp / "artifacts"
            root.mkdir()
            env = os.environ | {"AGENT_DOCS_ROOT": str(root)}
            description = " ".join(
                ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot"] * 4
            )

            result = self.run_script("--describe", description, env=env)

            self.assertEqual(result.returncode, 0, result.stderr)
            slug = Path(result.stdout.strip()).name.removeprefix(f"{date.today()}-")
            self.assertLessEqual(len(slug), 80)
            self.assertEqual(
                slug,
                "alpha-bravo-charlie-delta-echo-foxtrot-alpha-bravo-charlie-delta-echo-foxtrot",
            )

    def test_existing_issue_directory_is_reused_without_tracker_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            existing = root / "POPS-123-existing-work"
            existing.mkdir()
            env = os.environ | {"AGENT_DOCS_ROOT": str(root)}

            result = self.run_script("POPS-123", env=env)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(existing))

    def test_help_documents_all_arguments(self) -> None:
        result = self.run_script("-h", env=os.environ.copy())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Issue ID to look up or description for untracked work", result.stdout)
        self.assertIn("--jira", result.stdout)
        self.assertIn("--linear", result.stdout)
        self.assertIn("--describe", result.stdout)

if __name__ == "__main__":
    unittest.main()
