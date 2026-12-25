# ReplayBundleForge

**Build a portable replay manifest from explicitly selected project files.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Read only selected relative regular files, measure sizes and SHA-256 digests, attach an explicit replay argv and environment metadata. Reject symlinks/unsafe paths and missing entries; a separate pack function emits a deterministic ZIP from this validated inventory.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
replaybundleforge examples/clean.json
replaybundleforge examples/flagged.json --json
```

Or run without installing: `python replaybundleforge.py examples/clean.json`.

## Input contract

files list nonempty safe relative paths, replay list of nonempty strings, environment object (non-secret version metadata). Files must be under the manifest directory, no symlinks. 50MB total limit. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from replaybundleforge import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
selected: 2
present: 2
missing: 0
total_bytes: 86
exit: 0
```
### Flagged fixture

```text
selected: 2
present: 1
missing: 1
total_bytes: 78
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Replay argv is descriptive, never executed; archive includes selected files (review contents first), not external dependencies or hidden files automatically.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.

## Package a reproducible bundle

```bash
replaybundleforge examples/clean.json --pack replay.zip
```

The ZIP is deterministic (fixed metadata, sorted paths, stored bytes) and includes `replay-manifest.json`. Existing output paths are never overwritten. Inspect all selected files before packaging: the archive includes their actual content. The replay command is recorded, not executed, and is relative to the archive root. No environment installation or hidden-file capture happens automatically.

Archive paths reject Windows reserved device names, trailing space/dot, invalid Windows path characters and case-insensitive duplicate full paths. Review file contents before sharing. Keep the source directory stable while bundling.
