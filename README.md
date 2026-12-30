<div align="center">

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/ReplayBundleForge/actions/workflows/ci.yml)

<img src="assets/banner.svg" alt="ReplayBundleForge · Eight bytes. Different files." width="100%">

**Verify a replay manifest against local files and pinned SHA-256 digests before handing an experiment to someone else.**

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

## One-minute demo

Both files still exist and their sizes match the baseline. The pinned digest for `data.txt` is for the eight bytes `sample!\n`. The current [input](examples/data.txt) contains `example\n`, also eight bytes.

From the checkout with Python 3.11 or later

```bash
python replaybundleforge.py examples/pinned.json --json
```

[Input](examples/pinned.json) → [Full report](examples/pinned.report.json) · `REVIEW` · exit `1`.

<img src="assets/concept.svg" alt="Both files are present. The eight bytes in data.txt changed from sample! plus a newline to example plus a newline." width="100%">

> Recover the intended input or review the change before pinning a new digest. The replay command is recorded only.

<details>
<summary>Inspect the JSON example</summary>

Reported `summary`

```json
{"selected":2,"present":2,"missing":0,"total_bytes":86,"changed":1}
```

</details>

## How to lock a reviewed file set

Start from a reviewed report and build `expected_sha256` as `{row["path"]: row["sha256"] for row in report["details"]["files"]}`. Supply one 64-digit hexadecimal digest per selected path. Extra or missing keys are invalid. The comparison reports missing files separately from changed files and lists both hashes in `details.changed`.

Run the check first. A mismatch returns review code 1. Packing with `--pack` refuses a missing or changed file before opening the ZIP and exits 2. Keep the baseline separately from editable inputs. The digest checks equality with that baseline. Verify its source independently.

## Why ReplayBundleForge?

- A script moves without its input.
- A stale file enters a bundle.
- A replay depends on undocumented metadata.

## How it works

Read only selected relative regular files, measure sizes and SHA-256 digests, attach an explicit replay argv and environment metadata. Reject symlinks/unsafe paths and missing entries; a separate pack function emits a deterministic ZIP from this validated inventory.

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python replaybundleforge.py examples/clean.json
python -m pip install .
replaybundleforge examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
replaybundleforge examples/flagged.json
```

<img src="assets/demo.svg" alt="ReplayBundleForge terminal runs, clean.json exits 0 and flagged.json exits 1" width="100%">

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from replaybundleforge import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["files"][1] = "missing.txt"
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "selected": 2,
  "present": 1,
  "missing": 1,
  "total_bytes": 78
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
replaybundleforge examples/clean.json --json > report.json
```

## Input and output

List 1 to 1,000 distinct relative paths in `files`. They must stay under the manifest directory with no symlinks, and their contents may total up to 50,000,000 bytes. Use `replay` for an array of nonempty argument strings and `environment` for non-secret version metadata.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `files` | array (2) | array (2) |
| `replay` | array (2) | array (2) |
| `environment` | object (1) | object (1) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `selected` | `2` | `2` |
| `present` | `2` | `1` |
| `missing` | `0` | `1` |
| `total_bytes` | `86` | `78` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
replaybundleforge [-h] [--version] [--json] [--pack PATH] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

Replay argv is descriptive, never executed; archive includes selected files (review contents first), not external dependencies or hidden files automatically.

## Package a reproducible bundle

```bash
replaybundleforge examples/clean.json --pack replay.zip
```

The ZIP is deterministic (fixed metadata, sorted paths, stored bytes) and includes `replay-manifest.json`. Existing output paths are never overwritten. Inspect all selected files before packaging: the archive includes their actual content. The replay command is recorded, not executed, and is relative to the archive root. No environment installation or hidden-file capture happens automatically.

Every archive path component is checked for Windows device names on all platforms, including directories. Names such as `NUL .csv`, `COM¹.txt`, `LPT².log` and `CONOUT$` fail validation with exit `2` even under a missing directory. An ordinary missing file such as `missing/COM10.txt` gives a review result with exit `1` when checking the manifest.

Paths also reject trailing spaces or dots, invalid Windows path characters and case-insensitive duplicate full paths. Review file contents before sharing. Keep the source directory stable while bundling.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, standard library, v0.1.0, 0BSD" width="490">

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
