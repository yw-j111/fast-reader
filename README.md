# Fast Reader

[简体中文](README.zh-CN.md) · [CLI examples](docs/usage.md) · [Benchmarks](docs/benchmark.md) · [Privacy](docs/privacy.md)

Find a passage in a long document without sending every page to an agent. Fast Reader is a local CLI and Codex skill. It emits UTF-8 JSON Lines with source locations, bounded excerpts and a final status record. No API key or background service is needed.

**0.1.0 supports Windows x64 with 64-bit CPython 3.12.** Automated checks run on Windows. Ubuntu 24.04 x64 and macOS 15 (Apple Silicon and Intel) are experimental and unverified. To test them manually, select **Run workflow → Include experimental Linux and macOS tests**.

## Try it in this checkout

Start in the repository root. The installer creates a private `.fr-venv`, installs binary packages and checks the three local OCR models. Initial installation needs PyPI or an offline wheel directory. Allow space for dependencies. No global skill is registered or replaced.

**Windows PowerShell**

```powershell
.\install.ps1
$py = ".\.fr-venv\Scripts\python.exe"
& $py scripts/read.py README.md --find "source locations" --context 35 --no-cache
```

**Linux and macOS (experimental)**

```sh
sh install.sh
py=.fr-venv/bin/python
"$py" scripts/read.py README.md --find "source locations" --context 35 --no-cache
```

Set `FAST_READER_PYTHON` to the absolute path of a Python 3.12 executable if detection fails. On Debian-based systems install the matching venv package. For offline installation set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` to a directory of compatible wheels before running the installer.

## Choose a reading strategy

| Input | First step | When to go further |
| --- | --- | --- |
| PDF | `--inspect` or `--outline` | Select pages and use `--ocr all` for images mixed with text |
| DOCX, PPTX, XLSX | Read body text, tables or saved cell values | List embedded images with `--inspect`, then select `--media 1` |
| JPEG, PNG, TIFF, WebP, BMP, GIF | Local OCR | Use `--mode fine` for small print or `--mode photo` for perspective correction |
| UTF-8 TXT, MD, CSV, TSV, JSON | Search by line | Use `--stats` for character counts |

Check the final line for errors and continuation. Excerpts can omit relevant material. Review scans, formulas and important numbers visually. **Use `--no-cache` for sensitive documents.** Cached text is unencrypted.

For skill use, place a fresh checkout in a skill directory your agent discovers **before** installation. Keep an existing same-name skill untouched by using the CLI from a separate checkout. See [SKILL.md](SKILL.md).

## Maintenance

Run the same installer with `--uninstall` to remove only this checkout's managed environment. Keep source files and cached text or [clear the cache separately](docs/privacy.md). Uninstall before moving the checkout. [Testing and contribution guide](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Dependency notices](THIRD_PARTY.md).

Licensed under [AGPL-3.0-only](LICENSE).
