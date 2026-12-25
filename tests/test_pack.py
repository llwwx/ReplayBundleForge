import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from replaybundleforge import pack

ROOT = Path(__file__).resolve().parents[1] / "examples"


class BundleTest(unittest.TestCase):
    def test_deterministic_archive(self):
        x = json.loads((ROOT / "clean.json").read_text(encoding="utf8"))
        with tempfile.TemporaryDirectory() as d:
            a = Path(d) / "a.zip"
            b = Path(d) / "b.zip"
            pack(x, ROOT, a)
            pack(x, ROOT, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with zipfile.ZipFile(a) as z:
                self.assertEqual(
                    set(z.namelist()), {"data.txt", "script.py", "replay-manifest.json"}
                )
                manifest = json.loads(z.read("replay-manifest.json"))
                for r in manifest["details"]["files"]:
                    self.assertEqual(hashlib.sha256(z.read(r["path"])).hexdigest(), r["sha256"])
            work = Path(d) / "extracted"
            work.mkdir()
            with zipfile.ZipFile(a) as archive:
                archive.extractall(work)
            r = subprocess.run(
                [sys.executable, "script.py"], cwd=work, capture_output=True, text=True, check=True
            )
            self.assertEqual(r.stdout.strip(), "example")
            with self.assertRaises(FileExistsError):
                pack(x, ROOT, a)

    def test_no_partial_for_missing(self):
        x = json.loads((ROOT / "flagged.json").read_text(encoding="utf8"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.zip"
            with self.assertRaises(ValueError):
                pack(x, ROOT, p)
            self.assertFalse(p.exists())

    def test_reserved_names(self):
        x = json.loads((ROOT / "clean.json").read_text(encoding="utf8"))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                pack(dict(x, files=["NUL.txt"]), ROOT, Path(d) / "x.zip")
