"""Manage only the runtime created in this checkout."""

import argparse
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".fr-venv"
MARKER = ENV / ".fast-reader"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error("Use CPython 3.12 via FAST_READER_PYTHON")
    if ENV.is_symlink() or ENV.is_junction() or ENV.resolve() != ENV:
        parser.error("Refusing linked environment")
    if ENV.exists():
        if (
            not MARKER.is_file()
            or MARKER.is_symlink()
            or MARKER.read_text() != str(ROOT)
        ):
            parser.error("Unmanaged or moved .fr-venv; inspect it manually")
        if args.uninstall:
            if Path(sys.prefix).resolve() == ENV:
                parser.error("Use a Python interpreter outside .fr-venv")
            shutil.rmtree(ENV)
            print("Runtime removed. Source and cache retained.")
            return
    elif args.uninstall:
        print("No runtime installed.")
        return
    else:
        ENV.mkdir()
        MARKER.write_text(str(ROOT))
    venv.EnvBuilder(with_pip=True, symlinks=os.name != "nt").create(ENV)

    def run(*args):
        subprocess.run([str(PY), "-B", *args], cwd=ROOT, check=True)

    run(
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--only-binary=:all:",
        "-r",
        "requirements.txt",
    )
    run("-m", "pip", "check")
    run(
        "-c",
        "import pymupdf, docx, openpyxl, pptx, psutil, sys; sys.path.insert(0,'scripts'); import vision; vision.engine()",
    )
    run("scripts/read.py", "--version")
    print(f'Run "{PY}" scripts/read.py --help')


if __name__ == "__main__":
    main()
