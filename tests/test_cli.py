"""Check dispatch CSV generation and artifact visibility from the installed CLI."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipapp

ROOT = Path(__file__).resolve().parents[1]


class ExportTest(unittest.TestCase):
    """Use a fresh database and installed executable for each scenario."""

    def setUp(self):
        """Install the zipapp outside the checkout."""
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.directory = Path(directory)
        self.executable = self.directory / "export"
        zipapp.create_archive(ROOT / "src", self.executable, interpreter=sys.executable)

    def execute(self, command, *args):
        """Run one independent process against the test journal."""
        return subprocess.run([self.executable, command, "jobs.sqlite", *map(str, args)],
                              cwd=self.directory, capture_output=True, text=True, timeout=5)

    def test_notified_scanned_and_deleted_jobs(self):
        """Publish both successful reports while rejecting a deleted request's result."""
        result = self.execute("demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout),
                         {"notified": "id,kind\nN-17,inspection\n", "scanned": "id,kind\nS-04,repair\n",
                          "deleted": None, "deleted_published": False})

    def test_export_lifecycle(self):
        """Use separate processes to submit, scan, download and delete a report."""
        submitted = self.execute("submit", "south")
        self.assertEqual(submitted.returncode, 0, submitted.stderr)
        key = submitted.stdout.strip()
        self.assertEqual(self.execute("download", key).returncode, 1)
        self.assertEqual(self.execute("scan").stdout.strip(), key)
        self.assertEqual(self.execute("download", key).stdout, "id,kind\nS-04,repair\n")
        self.assertEqual(self.execute("delete", key).returncode, 0)
        self.assertEqual(self.execute("download", key).returncode, 1)
