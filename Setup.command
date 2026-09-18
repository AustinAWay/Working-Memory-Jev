#!/bin/zsh
set -eu
PASSAGE_APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PASSAGE_APP_DIR"
export PATH="$HOME/.local/bin:$PATH"
if command -v uv >/dev/null 2>&1; then
  if [[ ! -x "$PASSAGE_APP_DIR/.venv/bin/python" ]]; then
    uv venv --python 3.12 "$PASSAGE_APP_DIR/.venv"
  fi
  uv pip install --python "$PASSAGE_APP_DIR/.venv/bin/python" -r requirements.lock
else
  python3 -c 'import sys; assert sys.version_info >= (3,12), "Python 3.12 or newer is required."'
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.lock
fi
if [[ ! -f web/dist/index.html ]]; then
  cd web
  npm ci
  npm run build
fi
print 'Passage is ready. Open Start.command to launch it.'
