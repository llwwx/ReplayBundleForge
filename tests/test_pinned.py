"""Regression cases for pinned."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import replaybundleforge as tool

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name="pinned"):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf8"))


def check(**changes):
    return tool.analyze({**load(), **changes}, EXAMPLES)


class PinnedTest(unittest.TestCase):
    def test_example_and_cli(self):
        payload = load()
        expected = load("pinned.report")
        self.assertEqual(tool.analyze(payload, EXAMPLES), expected)
        self.assertEqual(payload, load())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(tool.main([str(EXAMPLES / "pinned.json"), "--json"]), 1)
        self.assertEqual(json.loads(output.getvalue()), expected)

    def test_unrepresentable_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for invalid in ("1e999", "[" * 10000 + "0" + "]" * 10000):
                path.write_text(
                    json.dumps(load())[:-1] + ', "extra":' + invalid + "}", encoding="utf8"
                )
                stderr, stdout = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(tool.main([str(path), "--json"]), 2)
                self.assertFalse(stdout.getvalue())
                self.assertIn("input error:", stderr.getvalue())

    def test_same_size_drift(self):
        report = check()
        self.assertEqual(report["summary"]["changed"], 1)
        (changed,) = report["details"]["changed"]
        self.assertEqual(changed["path"], "data.txt")
        self.assertEqual(changed["actual"], load("clean.report")["details"]["files"][0]["sha256"])
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "out.zip"
            with self.assertRaisesRegex(ValueError, "changed"):
                tool.pack(load(), EXAMPLES, archive)
            self.assertFalse(archive.exists())

    def test_matching_pins_pack(self):
        data = load()
        data["expected_sha256"] = {
            row["path"]: row["sha256"].upper() for row in load("clean.report")["details"]["files"]
        }
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "ok.zip"
            report = tool.pack(data, EXAMPLES, target)
            self.assertTrue(target.is_file())
            self.assertEqual(report["details"]["changed"], [])

    def test_missing_and_changed_are_disjoint(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "data.txt").write_bytes(b"different")
            report = tool.analyze(load(), Path(tmp))
            self.assertEqual(report["details"]["missing"], ["script.py"])
            self.assertEqual(report["summary"]["changed"], 1)

    def test_incomplete_or_invalid_pins(self):
        pins = load()["expected_sha256"]
        for value in (None, {}, dict(pins, x="0" * 64), dict(pins, **{"data.txt": "z" * 64})):
            with self.assertRaisesRegex(ValueError, "expected_sha256"):
                check(expected_sha256=value)

    def test_reserved_manifest_directory(self):
        with self.assertRaises(ValueError):
            tool.analyze(dict(load("clean"), files=["REPLAY-manifest.json/data"]), EXAMPLES)
