import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from cache import cache_dir  # noqa: E402


class RuntimeTests(unittest.TestCase):
    def test_cache_locations(self):
        home = Path.home()
        with patch.dict(
            os.environ,
            {
                "FAST_READER_CACHE_DIR": "",
                "XDG_CACHE_HOME": "relative",
                "LOCALAPPDATA": str(home),
            },
        ):
            for platform, tail in [
                ("win32", "FastReader/0.1"),
                ("darwin", "Library/Caches/FastReader/0.1"),
                ("linux", ".cache/fast-reader/0.1"),
            ]:
                with patch.object(sys, "platform", platform):
                    self.assertEqual(cache_dir(), home / tail)
            os.environ["FAST_READER_CACHE_DIR"] = str(home / "override")
            self.assertEqual(cache_dir(), home / "override")

    def test_explicit_context_across_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "测试.txt"
            path.write_text("0123456789中间abcdefghij", encoding="utf8")
            result = ""
            for offset in range(0, 18, 5):
                data = subprocess.check_output(
                    [
                        sys.executable,
                        "-B",
                        str(ROOT / "scripts" / "read.py"),
                        str(path),
                        "--no-cache",
                        "--find",
                        "中间",
                        "--context",
                        "8",
                        "--limit",
                        "5",
                        "--offset",
                        str(offset),
                    ]
                )
                row, stats = map(json.loads, data.splitlines())
                result += row["text"]
                self.assertEqual(
                    stats["next_offset"], offset + 5 if offset < 15 else None
                )
            self.assertEqual(result, "23456789中间abcdefgh")

    def test_bad_inputs_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "bad.docx").write_bytes(b"bad")
            with pymupdf.open() as pdf:
                pdf.new_page()
                pdf.save(
                    path / "locked.pdf",
                    encryption=pymupdf.PDF_ENCRYPT_AES_256,
                    user_pw="fixture",
                )
            (path / "ok.txt").write_text("完整", encoding="utf8")
            p = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "read.py"),
                    "--no-cache",
                    "bad.docx",
                    "locked.pdf",
                    "missing.txt",
                    "ok.txt",
                ],
                cwd=tmp,
                capture_output=True,
            )
            self.assertEqual(p.returncode, 1)
            rows = [json.loads(line) for line in p.stdout.splitlines()]
            self.assertEqual(rows[-1]["errors"], 3)
            self.assertEqual(rows[-2]["text"], "完整")


if __name__ == "__main__":
    unittest.main()
