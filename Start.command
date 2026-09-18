#!/bin/zsh
set -eu
PASSAGE_APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PASSAGE_APP_DIR"
if [[ -x "$PASSAGE_APP_DIR/.venv/bin/python" ]]; then
  PASSAGE_PYTHON="$PASSAGE_APP_DIR/.venv/bin/python"
elif [[ -x "$PASSAGE_APP_DIR/../../work/passage-venv/bin/python" ]]; then
  PASSAGE_PYTHON="$PASSAGE_APP_DIR/../../work/passage-venv/bin/python"
else
  "$PASSAGE_APP_DIR/Setup.command"
  PASSAGE_PYTHON="$PASSAGE_APP_DIR/.venv/bin/python"
fi
exec "$PASSAGE_PYTHON" run.py
