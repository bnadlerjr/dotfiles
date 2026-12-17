import os
import subprocess
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("gather-artifacts")


class GatherArtifactsTest(unittest.TestCase):
    def test_help_documents_all_arguments(self) -> None:
        result = subprocess.run(
            [SCRIPT, "--help"],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Issue ID to search for", result.stdout)
        self.assertIn(
            "List matching artifact paths without printing their contents",
            result.stdout,
        )
        self.assertIn("Include artifacts in archived directories", result.stdout)


if __name__ == "__main__":
    unittest.main()
