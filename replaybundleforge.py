"""Build a portable replay manifest from explicitly selected project files."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"number out of range: {value}")
    return parsed


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "ReplayBundleForge"
TAGLINE = "Build a portable replay manifest from explicitly selected project files."

_WINDOWS_DEVICES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "CONIN$",
    "CONOUT$",
    *(prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³"),
}


def _archive_parts(name):
    """Apply the same Windows name rules on every host before accessing the path."""
    parts = name.split("/")
    if parts[0].casefold() == "replay-manifest.json":
        raise ValueError("unsafe or reserved path")
    for part in parts:
        # Extensions and spaces immediately before the first dot do not
        # disambiguate devices such as NUL .csv or COM¹.log.
        stem = part.partition(".")[0].rstrip(" ").upper()
        if (
            not part
            or part.endswith((" ", "."))
            or stem in _WINDOWS_DEVICES
            or any(ord(ch) < 32 or ch in '<>:"\\|?*' for ch in part)
        ):
            raise ValueError("unsafe or reserved path")
    return parts


def _pins(data, files):
    """Require a complete set of path-specific digests when a baseline is supplied."""
    import re

    if "expected_sha256" not in data:
        return {}
    pins = data["expected_sha256"]
    if not isinstance(pins, dict) or pins.keys() != set(files):
        raise ValueError("expected_sha256 must cover exactly the selected files")
    if any(not isinstance(h, str) or not re.fullmatch("[0-9a-fA-F]{64}", h) for h in pins.values()):
        raise ValueError("expected_sha256 values require 64 hexadecimal characters")
    return {name: h.lower() for name, h in pins.items()}


def _read_snapshot(path, size):
    with path.open("rb") as stream:
        content = stream.read(size + 1)
    if len(content) != size:
        raise ValueError("selected file size changed")
    return content


def analyze(data, base_dir):
    files = data["files"]
    argv = data["replay"]
    env = data["environment"]
    if (
        not isinstance(files, list)
        or not files
        or len(files) > 1000
        or any(not isinstance(x, str) or not x for x in files)
        or len(set(files)) != len(files)
        or not isinstance(argv, list)
        or not argv
        or any(not isinstance(x, str) or not x for x in argv)
        or not isinstance(env, dict)
    ):
        raise ValueError("invalid manifest")
    out = []
    pins = _pins(data, files)
    changed = []
    missing = []
    total = 0
    base = base_dir.resolve()
    seen_paths = set()
    for name in sorted(files):
        parts = _archive_parts(name)
        if name.casefold() in seen_paths:
            raise ValueError("unsafe or reserved path")
        seen_paths.add(name.casefold())
        p = base
        for part in parts:
            p = p / part
            if p.is_symlink():
                raise ValueError("symlinks not permitted")
        if not p.resolve().is_relative_to(base):
            raise ValueError("file outside manifest directory")
        if not p.is_file():
            missing.append(name)
            continue
        size = p.stat().st_size
        total += size
        if total > 50_000_000:
            raise ValueError("archive limit exceeded")
        content = _read_snapshot(p, size)
        digest = hashlib.sha256(content).hexdigest()
        out.append({"path": name, "size": size, "sha256": digest})
        if pins and digest != pins[name]:
            changed.append({"path": name, "expected": pins[name], "actual": digest})
    result = report(
        not missing and not changed,
        {
            "selected": len(files),
            "present": len(out),
            "missing": len(missing),
            "total_bytes": total,
        },
        {"files": out, "missing": missing, "replay": argv, "environment": env},
    )
    if pins:
        result["summary"]["changed"] = len(changed)
        result["details"]["changed"] = changed
    return result


def pack(data, base_dir, output):
    """Create a deterministic archive; never overwrite an existing output."""
    result = analyze(data, base_dir)
    if not result["ok"]:
        raise ValueError("manifest contains missing or changed files")
    payload = {}
    for record in result["details"]["files"]:
        name = record["path"]
        path = base_dir.resolve() / name
        if path.resolve() != path or not path.is_file():
            raise ValueError("selected path changed")
        content = _read_snapshot(path, record["size"])
        if (
            len(content) != record["size"]
            or hashlib.sha256(content).hexdigest() != record["sha256"]
        ):
            raise ValueError("selected file changed during pack")
        payload[name] = content
    payload["replay-manifest.json"] = (
        json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2) + "\n"
    ).encode()
    # Exclusive open ensures an existing output cannot be overwritten.
    output = Path(output)
    with output.open("xb") as stream:
        try:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, content in sorted(payload.items()):
                    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, content)
        except BaseException:
            stream.close()
            output.unlink()
            raise
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    parser.add_argument("--pack", type=Path, help="create ZIP at a new path; never overwrite")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
            parse_float=_finite_float,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = (
            pack(data, ns.input.parent, ns.pack)
            if ns.pack is not None
            else analyze(data, ns.input.parent)
        )
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
