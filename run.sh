#!/bin/sh
set -eu

project_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$project_dir/.venv/bin/python" ]; then
    default_python="$project_dir/.venv/bin/python"
else
    default_python=python3
fi

exec "${PYTHON:-$default_python}" "$project_dir/src/cli.py" "$@"
