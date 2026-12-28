#!/bin/sh
set -eu
root=$(CDPATH='' cd "$(dirname "$0")" && pwd)
exec "${FAST_READER_PYTHON:-python3.12}" "$root/scripts/setup_env.py" "$@"
