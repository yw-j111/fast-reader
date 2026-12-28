"""Synthetic, isolated cold/warm PDF benchmark with optional local token counting."""

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pymupdf


def measure(path, *args):
    start = time.perf_counter()
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(Path(__file__).resolve().parents[1] / "scripts" / "read.py"),
            str(path),
            "--profile",
            *args,
        ],
        env={**os.environ, "FAST_READER_CACHE_DIR": str(path.parent / "cache")},
        capture_output=True,
        check=True,
    )
    elapsed = round((time.perf_counter() - start) * 1000)
    rows = [json.loads(line) for line in proc.stdout.splitlines()]
    stats = rows.pop()
    assert not stats["truncated"] and not stats["errors"] and not stats["cache_warning"]
    return {
        "wall_ms": elapsed,
        "peak_mb": stats["peak_mb"],
        "hits": stats["cache_hits"],
        "chars": stats["returned"],
    }, proc.stdout.decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tokens",
        action="store_true",
        help="Optional tiktoken o200k_base (first run downloads vocabulary)",
    )
    args = parser.parse_args()
    if args.tokens:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.pdf"
        with pymupdf.open() as doc:
            for i in range(34):
                page = doc.new_page()
                for j in range(20):
                    topic = "ring buffer" if i % 8 == 0 and j == 10 else "storage"
                    page.insert_text(
                        (36, 50 + j * 30),
                        f"Page {i + 1}, row {j + 1}. This section describes {topic} and its applications.",
                    )
            doc.save(path)
        result = {
            "os": platform.system(),
            "arch": platform.machine(),
            "python": platform.python_version(),
        }
        for name, flags in [
            ("full", ["--no-cache", "--limit", "100000", "--records", "100"]),
            ("cold", ["--find", "ring buffer", "--context", "80"]),
            ("warm", ["--find", "ring buffer", "--context", "80"]),
        ]:
            metrics, output = measure(path, *flags)
            assert output.count("ring buffer") == 5
            if args.tokens:
                metrics["jsonl_tokens"] = len(enc.encode_ordinary(output))
            result[name] = metrics
        assert result["cold"]["hits"] == 0 and result["warm"]["hits"] == 34
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
