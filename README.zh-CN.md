<div align="center">

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/ReplayBundleForge/actions/workflows/ci.yml)

<img src="assets/banner.zh-CN.svg" alt="ReplayBundleForge · 同样八字节，内容已经变了" width="100%">

**交付实验前对照清单检查本地文件和锁定的 SHA-256 摘要，找出缺失或被替换的输入。**

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

</div>

## 一分钟试跑

两个文件都存在，大小也与基线一致。`data.txt` 的基线内容是 8 个字节的 `sample!\n`，当前[输入](examples/data.txt) 却是同为 8 个字节的 `example\n`。

在仓库根目录用 Python 3.11 或更高版本运行

```bash
python replaybundleforge.py examples/pinned.json --json
```

[输入](examples/pinned.json) → [完整报告](examples/pinned.report.json)，`REVIEW`，退出码 `1`。

<img src="assets/concept.zh-CN.svg" alt="两个文件都在。data.txt 仍有 8 个字节，内容从 sample! 加换行变成了 example 加换行。" width="100%">

> 先找回原输入或复核变更，再决定是否更新摘要。清单只记录重放命令。

<details>
<summary>查看 JSON 示例</summary>

报告中的 `summary`

```json
{"selected":2,"present":2,"missing":0,"total_bytes":86,"changed":1}
```

</details>

## 如何固定已审阅的文件集合

从审阅过的报告中用 `{row["path"]: row["sha256"] for row in report["details"]["files"]}` 生成 `expected_sha256`。每个选中文件对应一个 64 位十六进制摘要。键不能遗漏或多出。报告分别列出缺失与内容变化，`details.changed` 提供预期和实际摘要。

先检查再打包。单独检查发现变化时退出码为 1。若带 `--pack`，发现缺失或变化会在创建 ZIP 之前拒绝打包，退出码为 2。请将基线与可改动的输入分开保管。摘要只能验证与基线是否一致，无法证明基线来源。

## 为什么用 ReplayBundleForge

- 脚本迁移时缺少输入。
- 旧文件混入归档。
- 重放依赖未记录的环境信息。

## 工作原理

只读取清单中选定的普通文件，记录大小和 SHA-256 摘要，附上重放参数与环境元数据。路径不安全或指向符号链接时拒绝处理。缺失项单独列出，只有清单通过才允许打包。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python replaybundleforge.py examples/clean.json
python -m pip install .
replaybundleforge examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
replaybundleforge examples/flagged.json
```

<img src="assets/demo.zh-CN.svg" alt="ReplayBundleForge 终端实录，clean.json 退出码 0，flagged.json 退出码 1" width="100%">

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "selected": 2,
  "present": 1,
  "missing": 1,
  "total_bytes": 78
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
replaybundleforge examples/clean.json --json > report.json
```

## 输入与输出

`files` 列出清单目录内 1 到 1,000 个互不重复的相对路径，不允许符号链接。选中文件的总大小不得超过 50,000,000 字节。`replay` 是由非空字符串组成的参数数组。`environment` 只应包含可公开的版本等元数据。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `files` | 数组 (2) | 数组 (2) |
| `replay` | 数组 (2) | 数组 (2) |
| `environment` | 对象 (1) | 对象 (1) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `selected` | `2` | `2` |
| `present` | `2` | `1` |
| `missing` | `0` | `1` |
| `total_bytes` | `86` | `78` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
replaybundleforge [-h] [--version] [--json] [--pack PATH] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

归档会写入所选文件的真实内容，分享前须逐项审查。工具只记录重放命令，不自动执行，也不会自动收集外部依赖或隐藏文件。

## 打包可复查的归档

归档固定元数据、按路径排序并原样存储字节，包含 `replay-manifest.json`。命令中的相对路径以归档根目录为基准。目标文件必须尚不存在，工具不会覆盖已有文件或自动安装环境。

在所有平台上，归档路径中的每一段都要检查 Windows 保留设备名，目录也包括在内。即使上级目录不存在，`NUL .csv`、`COM¹.txt`、`LPT².log`、`CONOUT$` 等名称也会触发输入错误，退出码为 `2`。只检查清单时，`missing/COM10.txt` 这样的普通缺失文件则会标为待复核，退出码为 `1`。

每一段也不能包含 Windows 禁用字符或以空格、句点结尾。完整路径忽略大小写后不可重复。分享前请检查文件内容，打包期间请保持源目录不变。

```bash
replaybundleforge examples/clean.json --pack replay.zip
```

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，仅用标准库，版本 0.1.0，0BSD" width="490">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
