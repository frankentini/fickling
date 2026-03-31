"""Tests for the fickling CLI, including --identify and --properties flags."""

import pickle
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from fickling.cli import main
from fickling.constants import EXIT_CLEAN, EXIT_ERROR


class TestCliIdentify(unittest.TestCase):
    """Tests for --identify and --properties CLI options (issue #101)."""

    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        tmpdir = Path(cls._tmpdir.name)

        # Plain pickle file
        cls.pickle_file = str(tmpdir / "test.pkl")
        with open(cls.pickle_file, "wb") as f:
            pickle.dump({"key": "value"}, f)

        # PyTorch v1.3-style ZIP with data.pkl
        cls.pytorch_v13_file = str(tmpdir / "model_v13.pt")
        with zipfile.ZipFile(cls.pytorch_v13_file, "w") as zf:
            zf.writestr("archive/data.pkl", pickle.dumps({"layer": [1, 2, 3]}))

        # Empty file (not a valid format)
        cls.empty_file = str(tmpdir / "empty.bin")
        Path(cls.empty_file).write_bytes(b"")

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_identify_pickle_file(self):
        """--identify on a raw pickle reports PyTorch v0.1.10 (stacked pickle heuristic)."""
        stdout = StringIO()
        with redirect_stdout(stdout):
            ret = main(["fickling", self.pickle_file, "--identify"])
        self.assertEqual(ret, EXIT_CLEAN)
        output = stdout.getvalue()
        self.assertIn("v0.1.10", output)

    def test_identify_pytorch_v13_zip(self):
        """--identify on a ZIP with data.pkl reports PyTorch v1.3."""
        stdout = StringIO()
        with redirect_stdout(stdout):
            ret = main(["fickling", self.pytorch_v13_file, "--identify"])
        self.assertEqual(ret, EXIT_CLEAN)
        self.assertIn("v1.3", stdout.getvalue())

    def test_identify_empty_file(self):
        """--identify on an empty file exits cleanly with no-format message."""
        stdout = StringIO()
        with redirect_stdout(stdout):
            ret = main(["fickling", self.empty_file, "--identify"])
        self.assertEqual(ret, EXIT_CLEAN)
        self.assertIn("may not be a PyTorch file", stdout.getvalue())

    def test_identify_stdin_rejected(self):
        """--identify rejects stdin (requires a file path)."""
        stderr = StringIO()
        with redirect_stderr(stderr):
            ret = main(["fickling", "-", "--identify"])
        self.assertEqual(ret, EXIT_ERROR)
        self.assertIn("require a file path", stderr.getvalue())

    def test_properties_pickle_file(self):
        """--properties prints low-level file properties."""
        stdout = StringIO()
        with redirect_stdout(stdout):
            ret = main(["fickling", self.pickle_file, "--properties"])
        self.assertEqual(ret, EXIT_CLEAN)
        output = stdout.getvalue()
        self.assertIn("properties:", output)
        self.assertIn("is_valid_pickle", output)

    def test_properties_pytorch_zip(self):
        """--properties on a PyTorch ZIP shows has_data_pkl."""
        stdout = StringIO()
        with redirect_stdout(stdout):
            ret = main(["fickling", self.pytorch_v13_file, "--properties"])
        self.assertEqual(ret, EXIT_CLEAN)
        output = stdout.getvalue()
        self.assertIn("has_data_pkl", output)

    def test_identify_mutually_exclusive_with_inject(self):
        """--identify and --inject are mutually exclusive."""
        stderr = StringIO()
        with self.assertRaises(SystemExit) as cm, redirect_stderr(stderr):
            main(["fickling", self.pickle_file, "--identify", "--inject", "print(1)"])
        self.assertNotEqual(cm.exception.code, 0)

    def test_properties_mutually_exclusive_with_check_safety(self):
        """--properties and --check-safety are mutually exclusive."""
        stderr = StringIO()
        with self.assertRaises(SystemExit) as cm, redirect_stderr(stderr):
            main(["fickling", self.pickle_file, "--properties", "--check-safety"])
        self.assertNotEqual(cm.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
