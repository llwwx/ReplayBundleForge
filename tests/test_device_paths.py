"""Portable path checks use names only. No device files are created."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from replaybundleforge import _archive_parts, analyze, main, pack


def manifest(name):
    return {"files": ["missing/" + name], "replay": ["ok"], "environment": {}}


class DevicePathTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_devices_are_rejected_before_walking_the_path(self):
        for name in ("NUL .csv", "nul   .tar.gz", "PrN .txt", "conin$", "CONOUT$.txt", "AUX"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "reserved path"):
                _archive_parts("missing/" + name)

    def test_port_digits_in_names_and_directories(self):
        for prefix in ("cOm", "LpT"):
            for digit in "123456789¹²³":
                for suffix in (".txt", " .bak", "/report.txt"):
                    name = prefix + digit + suffix
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, "reserved"):
                        analyze(manifest(name), self.root)

    def test_similar_names_remain_regular_missing_files(self):
        for name in ("COM10.txt", "report.NUL", "context.txt", "LPT2data", "COM¹x.txt"):
            with self.subTest(name=name):
                data = manifest(name)
                result = analyze(data, self.root)
                self.assertEqual(result["details"]["missing"], data["files"])

    def test_invalid_paths_never_produce_an_archive(self):
        target = self.root / "out.zip"
        for name in ("dir/../x", "./x", "x//y", "bad\\x", "x:y", "x.", "x ", "COM³.log"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "reserved path"):
                pack(manifest(name), self.root, target)
            self.assertFalse(target.exists())

    def test_cli_distinguishes_invalid_names_from_missing_files(self):
        path = self.root / "input.json"
        for name, code in (("COM¹.txt", 2), ("NUL .csv", 2), ("COM10.txt", 1)):
            path.write_text(json.dumps(manifest(name)), encoding="utf8")
            out, err = io.StringIO(), io.StringIO()
            with self.subTest(name=name), redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main([str(path), "--json"]), code)
            if code == 2:
                self.assertFalse(out.getvalue())
                self.assertIn("reserved path", err.getvalue())
            else:
                self.assertEqual(json.loads(out.getvalue())["summary"]["missing"], 1)
