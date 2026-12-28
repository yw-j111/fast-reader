# Contributing

Use an isolated checkout and follow the [installation guide](README.md). From the root, use the project interpreter in place of python below.

```sh
python -B -m unittest discover -s tests -v
python -B tests/check.py
python -B tests/benchmark.py
```

Use normal Python mode with assertions enabled. The OCR suite uses a local CJK font when available and falls back to Latin fixtures. Keep test inputs synthetic. Report the OS, architecture, Python version, command, expected behavior and a redacted failure. Never attach private documents or databases.

For style checks use Ruff 0.17.8 with `ruff check scripts tests` and `ruff format --check scripts tests`. Before release, verify the [CI matrix](.github/workflows/test.yml), review dependency notices and inspect the source archive for unwanted files. Only mark platforms tested after a native run.
